from __future__ import annotations
from datetime import datetime
import pandas as pd

AS_OF_DATE = pd.Timestamp('2026-06-30')

class LoanService:
    def __init__(self, csv_path: str):
        self.df = pd.read_csv(csv_path, dtype={'MobileNo': str, 'PIncode': str})
        self.df['Disbursement_date_parsed'] = pd.to_datetime(self.df['Disbursement_date'], format='%d-%m-%Y', errors='coerce')

    def _customer_rows(self, mobile: str) -> pd.DataFrame:
        rows = self.df[self.df['MobileNo'].astype(str) == str(mobile)]
        if rows.empty:
            raise KeyError('Customer not found')
        return rows

    def customer_profile(self, mobile: str) -> dict:
        rows = self._customer_rows(mobile)
        r = rows.iloc[0]
        return {
            'mobile': str(mobile), 'name': r['Name'], 'age': int(r['Age']),
            'gender': r['Gender'], 'employment_type': r['Employment_type'],
            'app_score': float(r['App_score']), 'imputed_income': int(r['Imputed_Income'])
        }

    def loans(self, mobile: str) -> list[dict]:
        rows = self._customer_rows(mobile)
        result = []
        for _, r in rows.iterrows():
            result.append(self._loan_dict(r))
        return result

    def _loan_dict(self, r) -> dict:
        status = str(r['Loan_status'])
        if status == 'Closed':
            remaining = 0
        else:
            disb = r['Disbursement_date_parsed']
            months_elapsed = max(0, (AS_OF_DATE.year - disb.year) * 12 + (AS_OF_DATE.month - disb.month)) if pd.notna(disb) else 0
            remaining = max(0, int(r['Tenure']) - months_elapsed)
        return {
            'lan': r['LAN'],
            'loan_type': r['Loan_type'],
            'loan_amount': int(r['Loan_amount']),
            'interest_rate': float(r['Interest']),
            'tenure_months': int(r['Tenure']),
            'outstanding_principal': int(r['Principal_amount']),
            'status': status,
            'disbursement_date': str(r['Disbursement_date']),
            'emi_amount': int(r['EMI_amount']),
            'remaining_emis': remaining,
            'dpd_30': None if pd.isna(r['DPD_30']) else str(r['DPD_30']),
            'dpd_90': None if pd.isna(r['DPD_90']) else str(r['DPD_90']),
        }

    def aggregate(self, mobile: str) -> dict:
        rows = self._customer_rows(mobile)
        active = rows[rows['Loan_status'].eq('Active')]
        outstanding = int(active['Principal_amount'].sum())
        emi = int(active['EMI_amount'].sum())
        loan_amount = int(active['Loan_amount'].sum())
        paid = max(0, loan_amount - outstanding)
        remaining = sum(self._loan_dict(r)['remaining_emis'] for _, r in active.iterrows())
        return {
            'active_loan_count': int(len(active)),
            'outstanding_balance': outstanding,
            'total_loan_amount_active': loan_amount,
            'amount_repaid_estimate': paid,
            'monthly_emi_total': emi,
            'remaining_emis_total': int(remaining),
            'repayment_status': 'On track' if active.empty or (active['DPD_30'].isna() & active['DPD_90'].isna()).all() else 'Delinquency history present'
        }
