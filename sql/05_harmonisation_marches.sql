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
, medians AS (
 SELECT *,PERCENTILE_CONT(spend,0.5) OVER(PARTITION BY market) AS median_spend FROM clients
)
SELECT market,COUNT(*) AS nb_clients,ROUND(AVG(spend),2) AS clv_moyenne_eur,
 ROUND(ANY_VALUE(median_spend),2) AS clv_mediane_eur,
 ROUND(100*AVG(IF(tier IN ('Very VIP','VIC'),1,0)),1) AS part_vic_pct,
 ROUND(100*AVG(IF(omnichannel,1,0)),1) AS part_omnicanal_pct,
 ROUND(100*AVG(IF(active,1,0)),1) AS taux_actifs_pct,
 ROUND(100*AVG(IF(acquisition_channel='Digital / en ligne',1,0)),1) AS part_acquisition_digitale_pct,
 ROUND(AVG(n_tx),2) AS transactions_moyennes
FROM medians GROUP BY 1 ORDER BY clv_moyenne_eur DESC;
