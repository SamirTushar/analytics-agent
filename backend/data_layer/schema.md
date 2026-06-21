# orders — DataCo supply-chain orders (one denormalized table)

```
orders(
  order_date          DATE,      -- point-in-time date column
  region              VARCHAR,   -- Europe | LATAM | Pacific Asia | USCA | Africa
  market              VARCHAR,   -- sub-region within a region
  category            VARCHAR,   -- Apparel | Electronics | Fan Shop | Golf | Outdoors
  product             VARCHAR,   -- SKU name within a category
  customer_name       VARCHAR,   -- PII
  customer_email      VARCHAR,   -- PII
  sales               DOUBLE,    -- order revenue, USD
  profit              DOUBLE,    -- order profit, USD (can be negative)
  late_delivery_risk  INTEGER    -- 1 = late delivery, 0 = on time
)
```

Point-in-time: filter `order_date <= '<as_of>'` for "as of" questions.
Reporting currency is USD.
