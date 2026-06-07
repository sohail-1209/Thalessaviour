import pandas as pd
import sqlite3

def ingest_csv():
    conn = sqlite3.connect('blood_donation_oltp.db')
    df = pd.read_csv('Dataset (1).csv')
    
    # Replace Pandas NaN with Python None for SQLite compatibility
    df = df.where(pd.notnull(df), None)

    # 1. Base Users
    users_cols = [
        'user_id', 'role', 'role_status', 'blood_group', 'gender', 
        'latitude', 'longitude', 'registration_date', 'donor_type', 
        'status', 'user_donation_active_status', 'inactive_trigger_comment'
    ]
    users_df = df[users_cols].drop_duplicates(subset=['user_id'])
    users_df.to_sql('users', conn, if_exists='append', index=False)

    # 2. Donation Stats
    stats_cols = [
        'user_id', 'last_contacted_date', 'last_donation_date', 'next_eligible_date',
        'donations_till_date', 'eligibility_status', 'cycle_of_donations',
        'total_calls', 'donated_earlier', 'calls_to_donations_ratio'
    ]
    stats_df = df[stats_cols].drop_duplicates(subset=['user_id'])
    stats_df.to_sql('user_donation_stats', conn, if_exists='append', index=False)

    # 3. Bridges
    bridges_cols = [
        'bridge_id', 'bridge_status', 'bridge_gender', 'bridge_blood_group',
        'quantity_required', 'last_transfusion_date', 'expected_next_transfusion_date',
        'status_of_bridge', 'frequency_in_days'
    ]
    bridges_df = df[bridges_cols].dropna(subset=['bridge_id']).drop_duplicates(subset=['bridge_id'])
    bridges_df.to_sql('bridges', conn, if_exists='append', index=False)

    # 4. User Bridges (Resolving duplicates to prevent PK errors)
    ub_cols = ['user_id', 'bridge_id', 'last_bridge_donation_date']
    ub_df = df[ub_cols].dropna(subset=['bridge_id']).drop_duplicates(subset=['user_id', 'bridge_id'])
    ub_df.to_sql('user_bridges', conn, if_exists='append', index=False)

    print(f"Ingested {len(users_df)} core users from CSV.")
    conn.close()

if __name__ == "__main__":
    ingest_csv()