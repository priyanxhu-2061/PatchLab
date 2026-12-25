import pytest

from plab.errors import LabError
from plab.workspace import copy_project, fingerprint, scan_for_remote_databases


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "मेरो project"  # space and non-English letters
    (root / "app").mkdir(parents=True)
    (root / "app/main.py").write_text("x = 1\n", encoding="utf-8")
    for name in [".env", ".env.local", "server.pem", "id_rsa", "data.sqlite3"]:
        (root / name).write_text("secret", encoding="utf-8")
    (root / ".env.example").write_text("SECRET_KEY=change-me\n", encoding="utf-8")
    (root / ".git").mkdir()
    (root / ".git/config").write_text("x")
    (root / ".venv").mkdir()
    (root / ".venv/pyvenv.cfg").write_text("x")
    return root


def test_copy_leaves_out_secrets_and_keeps_code(project, tmp_path):
    dest = tmp_path / "lab"
    copy_project(project, dest)
    files = {p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()}
    assert files == {"app/main.py", ".env.example"}


def test_copy_does_not_change_original(project, tmp_path):
    before = fingerprint(project)
    copy_project(project, tmp_path / "lab")
    assert fingerprint(project) == before


def test_fingerprint_notices_content_and_name_changes(project):
    before = fingerprint(project)
    (project / "app/main.py").write_text("x = 2\n", encoding="utf-8")
    changed = fingerprint(project)
    (project / "app/main.py").rename(project / "app/other.py")
    assert len({before, changed, fingerprint(project)}) == 3


def test_symlinks_are_not_followed(project, tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("private")
    folder = tmp_path / "outside_folder"
    folder.mkdir()
    (folder / "file.txt").write_text("private")
    try:
        (project / "link.txt").symlink_to(outside)
        (project / "link_folder").symlink_to(folder, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks unavailable")
    copy_project(project, tmp_path / "lab")
    assert not (tmp_path / "lab/link.txt").exists()
    assert not (tmp_path / "lab/link_folder").exists()


def test_large_files_are_left_out(project, tmp_path):
    (project / "big.bin").write_bytes(b"0" * (5 * 1024 * 1024 + 1))
    copy_project(project, tmp_path / "lab")
    assert not (tmp_path / "lab/big.bin").exists()


@pytest.mark.parametrize("url,blocked", [
    ("postgresql://u:p@db.example.com/app", True),
    ("mongodb+srv://u:p@cluster.mongodb.net", True),
    ("postgresql+asyncpg://u:p@localhost:5432/app", False),
    ("postgresql://u:p@db:5432/app", False),  # Docker service name
    ("postgresql://u:p@127.0.0.1:5432/app", False),
    ("rediss://cache.example.com:6379/0", True),
    ("postgresql://u:p@localhost,db.example.com/app", True),  # several hosts
    ("sqlite:///./app.db", False),
])
def test_remote_database_is_refused(project, url, blocked):
    (project / "app/db.py").write_text(f'URL = "{url}"\n')
    if blocked:
        with pytest.raises(LabError) as e:
            scan_for_remote_databases(project)
        assert e.value.code == "remote_database" and "u:p" not in e.value.message
    else:
        scan_for_remote_databases(project)
