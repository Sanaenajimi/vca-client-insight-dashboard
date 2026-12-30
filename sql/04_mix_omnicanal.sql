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

-- Only buyers; omni share on the overview instead uses all contacts.
SELECT market,IF(omnichannel,'Omnicanal','Mono-canal') AS segment,
 COUNT(*) AS nb_clients,ROUND(AVG(spend),2) AS clv_moyenne_eur
FROM clients WHERE n_tx>0 GROUP BY 1,2 ORDER BY 1,2;
