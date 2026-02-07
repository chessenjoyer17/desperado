from pprint import pprint

from demo.domain import ActiveInCountriesSpec, AdultUsersSpec, User, UserRepo

ADULT_SPEC = AdultUsersSpec(min_age=18)
COUNTRY_SPEC = ActiveInCountriesSpec(countries=("RU", "US"))


def interactor(repo: UserRepo) -> None:
    users = [
        User(id=1, age=17, country="RU", is_active=True),
        User(id=2, age=18, country="RU", is_active=True),
        User(id=3, age=25, country="FI", is_active=False),
        User(id=4, age=30, country="FI", is_active=True),
        User(id=5, age=40, country="US", is_active=True),
    ]
    repo.add_many(users)
    repo.commit()  # !!! ANTI-PATTERN !!!

    adult_users = repo.select_satisfying(ADULT_SPEC)
    print("Adult users")
    pprint(adult_users)

    country_users = repo.select_satisfying(COUNTRY_SPEC)
    print("Country users")
    pprint(country_users)
