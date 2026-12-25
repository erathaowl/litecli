import sys

from litecli.packages.prompt_utils import confirm_destructive_query


def test_confirm_destructive_query_notty():
    assert sys.stdin.isatty() is False

    sql = "drop database foo;"
    assert confirm_destructive_query(sql) is None
