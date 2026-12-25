from plab.recipes.base import Recipe
from plab.recipes.expired_login import ExpiredLogin
from plab.recipes.leaking_error import LeakingError
from plab.recipes.missing_login_check import MissingLoginCheck
from plab.recipes.missing_owner_check import MissingOwnerCheck
from plab.recipes.raw_sql_query import RawSqlQuery
from plab.recipes.unprotected_field import UnprotectedField

RECIPES: dict[str, Recipe] = {
    recipe.id: recipe for recipe in [
        MissingLoginCheck(), LeakingError(), MissingOwnerCheck(), RawSqlQuery(), UnprotectedField(),
        ExpiredLogin(),
    ]
}
