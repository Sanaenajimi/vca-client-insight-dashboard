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
, rfm AS (
 SELECT *,DATE_DIFF(DATE '2026-07-31',last_purchase,DAY) AS recence_jours FROM clients WHERE n_tx>0
), scores AS (
 SELECT *, LEAST(5,1+FLOOR(5*PERCENT_RANK() OVER(ORDER BY recence_jours DESC))) AS score_r,
 LEAST(5,1+FLOOR(5*PERCENT_RANK() OVER(ORDER BY n_tx))) AS score_f,
 LEAST(5,1+FLOOR(5*PERCENT_RANK() OVER(ORDER BY spend))) AS score_m
 FROM rfm
), segments AS (
 SELECT *,CASE WHEN score_r>=4 AND score_f>=4 AND score_m>=4 THEN 'Champions'
 WHEN score_r>=3 AND score_f>=3 THEN 'Clients fidèles'
 WHEN score_r<=2 AND score_f>=3 AND score_m>=3 THEN 'À risque'
 WHEN score_r<=2 AND score_f<=2 THEN 'Perdus'
 WHEN score_r>=4 AND score_f<=2 THEN 'Prometteurs' ELSE 'Standard' END AS segment
 FROM scores
), expanded AS (
 SELECT *,market AS market_key FROM segments
 UNION ALL SELECT *,'Tous marchés' FROM segments
)
SELECT market_key AS market,segment,COUNT(*) AS nb_clients,ROUND(AVG(spend),2) AS montant_moyen_eur,
 ROUND(AVG(recence_jours),2) AS recence_moyenne_jours,ROUND(AVG(n_tx),2) AS frequence_moyenne,
 ROUND(AVG(score_r),2) AS score_r_moy,ROUND(AVG(score_f),2) AS score_f_moy,ROUND(AVG(score_m),2) AS score_m_moy
FROM expanded GROUP BY 1,2 ORDER BY 1,2;
