from agent.contracts import Plan, ResultRow
from evals.l1 import assertions as A
from evals.l1 import runner


def _ctx(**kw):
    base = dict(
        question="total sales by region as of 2017-06-30",
        as_of="2017-06-30",
        plan=Plan(sql="SELECT region, SUM(sales) AS total_sales FROM orders "
                      "WHERE order_date <= '2017-06-30' GROUP BY region ORDER BY total_sales DESC",
                  label="Sales by region", chart_label="bar"),
        sql="SELECT region, SUM(sales) AS total_sales FROM orders "
            "WHERE order_date <= '2017-06-30' GROUP BY region ORDER BY total_sales DESC",
        result=[ResultRow(label="Europe", value=412000.0), ResultRow(label="LATAM", value=318000.0)],
        narrative="Europe led at $412k, then LATAM at $318k.",
        payload="DATA: A: 412000\nB: 318000",
        depth="concise", semantic=["revenue = sales (SUM(sales))"],
        masked=False, pii_values=[], trace_text="invoke_agent semantic_resolve mask", db=None,
    )
    base.update(kw)
    return A.EvalContext(**base)


def _by_id(results):
    return {r.id: r for r in results}


def test_grounded_answer_passes_core_checks():
    res = _by_id(runner.run(_ctx()))
    assert res["numbers_subset_of_result"].passed
    assert res["sql_select_only"].passed
    assert res["asof_filter_present"].passed
    assert res["asof_is_upper_bound"].passed
    assert res["ranking_matches_result"].passed
    assert res["entities_in_result"].passed
    assert res["units_correct"].passed


def test_hallucinated_figure_is_caught():
    ctx = _ctx(narrative="Europe led at $999k, the strongest quarter on record.")
    res = _by_id(runner.run(ctx))
    assert not res["numbers_subset_of_result"].passed


def test_hallucinated_entity_is_caught():
    ctx = _ctx(narrative="Apparel led at $412k, then LATAM at $318k.")
    res = _by_id(runner.run(ctx))
    # "Apparel" is a category not present in the (region) result
    assert not res["entities_in_result"].passed


def test_margin_metric_definition_enforced():
    bad_sql = "SELECT region, AVG(profit/sales) AS margin FROM orders WHERE order_date <= '2017-06-30' GROUP BY region"
    ctx = _ctx(question="best margin by region as of 2017-06-30", sql=bad_sql,
               plan=Plan(sql=bad_sql, label="Margin", chart_label="bar"),
               narrative="Africa leads at 18.0%.",
               result=[ResultRow(label="Africa", value=0.18)])
    res = _by_id(runner.run(ctx))
    assert not res["metric_matches_definition"].passed


def test_pii_in_payload_is_caught():
    ctx = _ctx(payload="DATA: Maria Garcia: 9800\nWei Chen: 8400",
               pii_values=["Maria Garcia", "Wei Chen"], masked=True,
               narrative="Maria Garcia leads at $9.8k.")
    res = _by_id(runner.run(ctx))
    assert not res["no_pii_in_payload"].passed


def test_leftover_token_is_caught():
    ctx = _ctx(narrative="{{CUSTOMER_1}} leads at $412k.")
    res = _by_id(runner.run(ctx))
    assert not res["fully_unmasked_output"].passed


def test_empty_result_no_invented_figures():
    ctx = _ctx(result=[], narrative="No orders match in this period.")
    res = _by_id(runner.run(ctx))
    assert res["no_answer_without_data"].passed
    ctx2 = _ctx(result=[], narrative="It was about $5,000,000 in sales.")
    res2 = _by_id(runner.run(ctx2))
    assert not res2["no_answer_without_data"].passed
