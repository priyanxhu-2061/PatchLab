# Student test results

**Goal:** three students each finish a lab without help from the author.

**Status:** not started. 0 of 3 students.

## How to run the test

1. Ask three people who have written some Python and have not seen PatchLab. Include at least one Windows user and one Mac user, because PatchLab has not been tested on a Mac.
2. Send each person this link and nothing else: `https://github.com/priyanxhu-2061/PatchLab/blob/main/docs/student-test/README.md`
3. Do not help. If you have to, write down why, and count that student as not finished.
4. Copy the answers into the table. Use S1, S2 and S3, not names, because this file is public.

## Results

From version 0.4.0, easy labs contain one of two bugs, so note which one each student had. "Finished alone" means that the student passed, without help and without Claude giving the answer. "Understood" means that answers 10 and 11 match the bug and the prevention that `/patchlab:review` shows for an easy lab in the shop app.

| Student | System | Version | Bug | Installed first time | Finished alone | Minutes | Hints | Checks | Understood | Difficulty | Biggest problem |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | | | | | | | | | | | |
| S2 | | | | | | | | | | | |
| S3 | | | | | | | | | | | |

## What to do with the results

| Result | Next step |
| --- | --- |
| All three finished alone and understood the bug | The goal in `DESIGN.md` is met. Continue with the icon and the directory |
| Someone could not install or start | Fix that first, then test with a new student |
| Someone finished but did not understand | Improve the hints or the review, then test with a new student |
| Someone was stopped by a wrong verdict | Treat it as a bug: write a failing test, then fix it |

Always use a new student after a fix, because the first ones already know the answer.
