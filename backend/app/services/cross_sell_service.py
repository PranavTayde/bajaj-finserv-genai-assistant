from __future__ import annotations
import pandas as pd

class CrossSellEngine:
    """Deterministic campaign logic. It makes no investment-suitability decision."""
    def __init__(self, df: pd.DataFrame):
        self.df = df

    def evaluate(self, mobile: str) -> dict:
        rows = self.df[self.df['MobileNo'].astype(str) == str(mobile)]
        if rows.empty:
            raise KeyError('Customer not found')
        active = rows[rows['Loan_status'].eq('Active')]
        if active.empty:
            return {'eligible': False, 'score': 0, 'reasons': ['No active loan found for this campaign.'], 'recommended_product': None, 'campaign': 'Bajaj AMC mutual-fund cross-sell'}

        app_score = float(rows.iloc[0]['App_score'])
        clean = active['DPD_30'].isna().all() and active['DPD_90'].isna().all()
        score = 0
        reasons = []
        if clean:
            score += 40
            reasons.append('No DPD-30 or DPD-90 history is present on the active loan(s).')
        else:
            reasons.append('DPD history is present on an active loan, so the campaign is not triggered.')
        if app_score >= 8.0:
            score += 40
            reasons.append(f'App score is {app_score:.1f}, meeting the campaign threshold of 8.0.')
        else:
            reasons.append(f'App score is {app_score:.1f}, below the campaign threshold of 8.0.')
        if len(active) >= 1:
            score += 20
            reasons.append('Customer has an active loan relationship.')

        eligible = clean and app_score >= 8.0
        product = 'Bajaj Finserv Small Cap Fund' if eligible else None
        return {
            'eligible': eligible,
            'score': score,
            'reasons': reasons,
            'recommended_product': product,
            'campaign': 'Bajaj AMC mutual-fund cross-sell',
            'disclaimer': 'Campaign eligibility only; not an investment-suitability or financial-advice decision.'
        }
