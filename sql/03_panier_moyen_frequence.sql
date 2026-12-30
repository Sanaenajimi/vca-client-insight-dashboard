-- BigQuery Standard SQL, same window as analysis/build_dashboard_data.py
WITH tx AS (
 SELECT * FROM `client_insight.transactions`
 WHERE DATE(transaction_date)>=DATE '2024-09-01' AND DATE(transaction_date)<DATE '2026-08-01'
), per_customer AS (
 SELECT market,category,customer_id,COUNT(*) AS n,SUM(amount_eur) AS spend
 FROM tx GROUP BY 1,2,3
 UNION ALL
 SELECT 'Tous marchés',category,customer_id,COUNT(*),SUM(amount_eur)
 FROM tx GROUP BY 2,3
)
SELECT market,category,COUNT(*) AS nb_clients_acheteurs,SUM(n) AS nb_transactions,
 ROUND(SUM(spend),2) AS montant_total_eur,ROUND(SAFE_DIVIDE(SUM(spend),SUM(n)),2) AS panier_moyen_eur,
 ROUND(AVG(n),2) AS frequence_moyenne
FROM per_customer GROUP BY 1,2 ORDER BY 1,5 DESC;
