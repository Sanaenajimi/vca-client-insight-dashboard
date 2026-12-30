-- BigQuery Standard SQL. Observation window: 2024-09-01 inclusive to 2026-08-01 exclusive.
-- Values are simulated. Revenue observed per CRM contact, not predictive CLV.
WITH tx AS (
 SELECT * FROM `client_insight.transactions`
 WHERE DATE(transaction_date) >= DATE '2024-09-01' AND DATE(transaction_date) < DATE '2026-08-01'
), facts AS (
 SELECT c.customer_id, c.market, c.acquisition_channel,
        COALESCE(SUM(t.amount_eur),0) AS spend, COUNT(t.transaction_id) AS n_tx,
        COUNT(DISTINCT t.channel) AS n_channels, MIN(DATE(t.transaction_date)) AS first_purchase,
        MAX(DATE(t.transaction_date)) AS last_purchase
 FROM `client_insight.customers` c LEFT JOIN tx t USING(customer_id)
 GROUP BY 1,2,3
), clients AS (
 SELECT *, CASE WHEN spend >= 220000 THEN 'Very VIP' WHEN spend >= 65000 THEN 'VIC'
                WHEN spend >= 18000 THEN 'Client fidèle' ELSE 'Découverte' END AS tier,
        COALESCE(last_purchase >= DATE '2026-02-01',FALSE) AS active, n_channels>1 AS omnichannel
 FROM facts
)
, buyers AS (
 SELECT customer_id,market,DATE_TRUNC(first_purchase,MONTH) AS cohort_month
 FROM clients WHERE n_tx>0
), activity AS (
 SELECT DISTINCT customer_id,DATE_TRUNC(DATE(transaction_date),MONTH) AS activity_month FROM tx
), matrix AS (
 SELECT b.market,b.cohort_month,month_offset AS month_number,COUNT(*) AS eligible_clients,
        COUNTIF(a.customer_id IS NOT NULL) AS active_clients
 FROM buyers b CROSS JOIN UNNEST(GENERATE_ARRAY(0,12)) AS month_offset
 LEFT JOIN activity a ON a.customer_id=b.customer_id AND
 a.activity_month=DATE_ADD(b.cohort_month,INTERVAL month_offset MONTH)
 WHERE DATE_ADD(b.cohort_month,INTERVAL month_offset MONTH)<=DATE '2026-07-01'
 GROUP BY 1,2,3
)
-- Use SELECT * FROM matrix for market/cohort drilldown (includes zero-activity cells).
SELECT month_number,SUM(eligible_clients) AS eligible_clients,SUM(active_clients) AS active_clients,
 ROUND(100*SAFE_DIVIDE(SUM(active_clients),SUM(eligible_clients)),1) AS retention_pct
FROM matrix GROUP BY 1 ORDER BY 1;
