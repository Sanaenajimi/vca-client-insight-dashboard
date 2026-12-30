"""Rebuild the synthetic client dashboard and its JSON from the three CSV files."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
START = pd.Timestamp("2024-09-01")
END = pd.Timestamp("2026-08-01")  # exclusive, 23 complete calendar months
TIER_ORDER = ["Découverte", "Client fidèle", "VIC", "Very VIP"]
MARKET_ORDER = ["France (siège)", "USA", "Japon", "Chine", "Moyen-Orient"]

def load_data(data_dir):
    customers = pd.read_csv(Path(data_dir) / "customers.csv")
    tx = pd.read_csv(Path(data_dir) / "transactions.csv", parse_dates=["transaction_date"])
    touchpoints = pd.read_csv(Path(data_dir) / "touchpoints.csv", parse_dates=["touchpoint_date"])
    assert customers.customer_id.is_unique and tx.transaction_id.is_unique
    assert tx.customer_id.isin(customers.customer_id).all()
    assert tx.amount_eur.notna().all() and (tx.amount_eur >= 0).all()
    assert ((tx.transaction_date >= START) & (tx.transaction_date < END)).all()
    return customers, tx, touchpoints

def prepare_customers(customers, tx):
    """Transaction-derived facts, never inferred from acquisition dates or churn flags."""
    c = customers[["customer_id", "market", "acquisition_channel"]].copy()
    facts = tx.groupby("customer_id").agg(first_purchase_date=("transaction_date","min"),
        last_purchase_date=("transaction_date","max"), spend=("amount_eur","sum"),
        n_tx=("transaction_id","size"),n_channels=("channel","nunique")).reset_index()
    c = c.merge(facts, on="customer_id", how="left", validate="one_to_one")
    c[["spend","n_tx","n_channels"]] = c[["spend","n_tx","n_channels"]].fillna(0)
    c["active"] = c.last_purchase_date.ge(END - pd.DateOffset(months=6))
    c["omnichannel"] = c.n_channels.gt(1)
    c["tier"] = np.select([c.spend.ge(220000), c.spend.ge(65000), c.spend.ge(18000)],
                           ["Very VIP","VIC","Client fidèle"], default="Découverte")
    return c

def value_rows(c, keys):
    rows = c.groupby(keys, observed=True).agg(nb_clients=("customer_id","size"),
        clv_moyenne_eur=("spend","mean"),clv_mediane_eur=("spend","median"),
        transactions_moyennes=("n_tx","mean")).reset_index()
    return rows.round({"clv_moyenne_eur":2,"clv_mediane_eur":2,"transactions_moyennes":2}).to_dict("records")

def build_overview(c, tx):
    return {"nb_clients":len(c),"nb_acheteurs":int(c.n_tx.gt(0).sum()),
            "nb_transactions":len(tx),"nb_marches":c.market.nunique(),
            "clv_moyenne_eur":round(float(c.spend.mean()),2),
            "part_omnicanal_pct":round(float(c.omnichannel.mean()*100),1),
            "taux_actifs_6m_pct":round(float(c.active.mean()*100),1),
            "part_vic_pct":round(float(c.tier.isin(["VIC","Very VIP"]).mean()*100),1),
            "montant_total_eur":round(float(tx.amount_eur.sum()),2),
            "panier_moyen_eur":round(float(tx.amount_eur.mean()),2)}

def build_cohortes(c, tx):
    """Eligible buyer cohorts only, including zero-activity cells; weighted by cohort size."""
    buyers = c[c.n_tx.gt(0)][["customer_id","market","first_purchase_date"]].copy()
    buyers["cohort_month"] = buyers.first_purchase_date.dt.to_period("M")
    activity = tx[["customer_id","transaction_date"]].copy()
    activity["activity_month"] = activity.transaction_date.dt.to_period("M")
    activity = activity[["customer_id","activity_month"]].drop_duplicates()
    observed = buyers.merge(activity, on="customer_id", how="inner")
    observed["month_number"] = (observed.activity_month.astype("int64") -
                                observed.cohort_month.astype("int64"))
    inactive_after = (END-pd.Timedelta(days=1)).to_period("M")
    matrix=[]
    for (market,month),group in buyers.groupby(["market","cohort_month"]):
        n = len(group)
        subset = observed[(observed.market==market)&(observed.cohort_month==month)]
        for offset in range(13):
            if month+offset > inactive_after:
                continue
            active = int(subset.loc[subset.month_number.eq(offset),"customer_id"].nunique())
            matrix.append({"market":market,"cohort_month":str(month),"month_number":offset,
                           "eligible_clients":n,"active_clients":active})
    m = pd.DataFrame(matrix)
    curve=[]
    for offset,group in m.groupby("month_number"):
        n=int(group.eligible_clients.sum()); k=int(group.active_clients.sum())
        curve.append({"month_number":int(offset),"retention_pct":round(100*k/n,1),
                      "eligible_clients":n,"active_clients":k})
    return curve,matrix

def build_harmonisation(c):
    rows=[]
    for market,g in c.groupby("market"):
        rows.append({"market":market,"nb_clients":len(g),
          "clv_moyenne_eur":round(float(g.spend.mean()),2),
          "clv_mediane_eur":round(float(g.spend.median()),2),
          "part_vic_pct":round(float(g.tier.isin(["VIC","Very VIP"]).mean()*100),1),
          "part_omnicanal_pct":round(float(g.omnichannel.mean()*100),1),
          "taux_actifs_pct":round(float(g.active.mean()*100),1),
          "part_acquisition_digitale_pct":round(float(g.acquisition_channel.eq("Digital / en ligne").mean()*100),1),
          "transactions_moyennes":round(float(g.n_tx.mean()),2)})
    return sorted(rows,key=lambda x:x["clv_moyenne_eur"],reverse=True)

def build_mix_omnicanal(c):
    buyers=c[c.n_tx.gt(0)].copy()
    buyers["segment"] = np.where(buyers.omnichannel,"Omnicanal","Mono-canal")
    return buyers.groupby(["market","segment"]).agg(nb_clients=("customer_id","size"),
        clv_moyenne_eur=("spend","mean")).reset_index().round({"clv_moyenne_eur":2}).to_dict("records")

def build_aov_frequence(tx, by_market=False):
    keys=["market","category"] if by_market else ["category"]
    per=tx.groupby(keys+["customer_id"]).agg(n=("transaction_id","size"),spend=("amount_eur","sum")).reset_index()
    out=per.groupby(keys).agg(nb_clients_acheteurs=("customer_id","size"),
           nb_transactions=("n","sum"),montant_total_eur=("spend","sum")).reset_index()
    out["panier_moyen_eur"]=out.montant_total_eur/out.nb_transactions
    out["frequence_moyenne"]=out.nb_transactions/out.nb_clients_acheteurs
    return out.sort_values("panier_moyen_eur",ascending=False).round(2).to_dict("records")

def score(series, ascending=True):
    """Same as BigQuery PERCENT_RANK with ties (rank min), not arbitrary NTILE."""
    if len(series)<=1:
        return pd.Series(1,index=series.index)
    return (np.floor((series.rank(method="min",ascending=ascending)-1)/(len(series)-1)*5)+1).clip(upper=5).astype(int)

def build_rfm(c, by_market=False):
    r=c[c.n_tx.gt(0)].copy()
    r["recence_jours"]=(END-pd.Timedelta(days=1)-r.last_purchase_date).dt.days
    r["score_r"]=score(r.recence_jours,ascending=False)
    r["score_f"]=score(r.n_tx)
    r["score_m"]=score(r.spend)
    R,F,M=r.score_r,r.score_f,r.score_m
    r["segment_rfm"]=np.select([(R>=4)&(F>=4)&(M>=4),(R>=3)&(F>=3),(R<=2)&(F>=3)&(M>=3),
            (R<=2)&(F<=2),(R>=4)&(F<=2)],["Champions","Clients fidèles","À risque","Perdus","Prometteurs"],default="Standard")
    keys=["market","segment_rfm"] if by_market else ["segment_rfm"]
    out=r.groupby(keys).agg(nb_clients=("customer_id","size"),montant_moyen_eur=("spend","mean"),
        recence_moyenne_jours=("recence_jours","mean"),frequence_moyenne=("n_tx","mean"),
        score_r_moy=("score_r","mean"),score_f_moy=("score_f","mean"),score_m_moy=("score_m","mean")).reset_index()
    return out.rename(columns={"segment_rfm":"segment"}).round(2).to_dict("records")

def build_data(customers,tx,touchpoints):
    c=prepare_customers(customers,tx)
    curve,matrix=build_cohortes(c,tx)
    counts=touchpoints["type"].value_counts().rename_axis("type").reset_index(name="nb")
    counts["part_pct"]=(counts.nb/counts.nb.sum()*100).round(1)
    return {"observation_start":str(START.date()),"observation_end_exclusive":str(END.date()),
      "overview":{**build_overview(c,tx),"taux_retention_12m_pct":next((v["retention_pct"] for v in curve if v["month_number"]==12),None)},
      "clv_par_marche_tier":value_rows(c,["market","tier"]),
      "clv_par_tier":value_rows(c,["tier"]),
      "harmonisation_marches":build_harmonisation(c),
      "mix_omnicanal":build_mix_omnicanal(c),
      "aov_frequence":build_aov_frequence(tx),
      "aov_frequence_par_marche":build_aov_frequence(tx,True),
      "cohortes_retention":curve,"cohortes_matrice":matrix,
      "rfm_segments":build_rfm(c),"rfm_par_marche":build_rfm(c,True),
      "touchpoints_summary":counts.to_dict("records")}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--data-dir",type=Path,default=ROOT/"data")
    parser.add_argument("--out",type=Path,default=ROOT/"dashboard/vca_dashboard_data.json")
    parser.add_argument("--skip-html",action="store_true")
    args=parser.parse_args()
    data=build_data(*load_data(args.data_dir))
    payload=json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(payload+"\n",encoding="utf-8")
    if not args.skip_html:
        template=(ROOT/"dashboard/template.html").read_text(encoding="utf-8")
        assert template.count("__DATA_JSON__")==1
        ui={k:v for k,v in data.items() if k not in {"cohortes_matrice","aov_frequence_par_marche","rfm_par_marche"}}
        html=template.replace("__DATA_JSON__",json.dumps(ui,ensure_ascii=False,allow_nan=False,separators=(",",":")).replace("</","<\\/"))
        for path in [ROOT/"docs/index.html",ROOT/"dashboard/vca_client_insight_dashboard.html"]:
            path.write_text(html,encoding="utf-8")
    print("Overview:",json.dumps(data["overview"],ensure_ascii=False))

if __name__=="__main__":
    main()
