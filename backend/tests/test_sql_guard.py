from agent import sql_guard


def test_select_only_passes():
    ok, _ = sql_guard.validate("SELECT region, SUM(sales) FROM orders GROUP BY region")
    assert ok


def test_rejects_write_and_ddl():
    for bad in ["DROP TABLE orders", "DELETE FROM orders", "UPDATE orders SET x=1",
                "INSERT INTO orders VALUES (1)"]:
        ok, _ = sql_guard.validate(bad)
        assert not ok, bad


def test_rejects_select_star_but_allows_count_star():
    assert not sql_guard.validate("SELECT * FROM orders")[0]
    assert sql_guard.validate("SELECT COUNT(*) FROM orders")[0]


def test_rejects_multiple_statements():
    assert not sql_guard.validate("SELECT 1; SELECT 2")[0]
