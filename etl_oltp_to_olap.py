import sqlite3
import pandas as pd

def create_olap_system():
    # 1. Connect to both databases
    oltp_conn = sqlite3.connect('blood_donation_oltp.db')
    olap_conn = sqlite3.connect('blood_donation_olap.db')
    
    print("Extracting data from OLTP system...")

    # ==========================================
    # EXTRACT & TRANSFORM: DIMENSIONS
    # ==========================================
    
    # --- Dim User ---
    # Denormalizing user data: Joining core users, health profiles, preferences, and static stats
    dim_user_query = """
        SELECT 
            u.user_id, u.blood_group, u.gender, u.city, u.area, u.donor_type, 
            u.registration_date, u.status, u.user_donation_active_status,
            hp.has_chronic_conditions, p.transportation_mode, p.preferred_frequency,
            s.eligibility_status
        FROM users u
        LEFT JOIN user_health_profiles hp ON u.user_id = hp.user_id
        LEFT JOIN user_preferences p ON u.user_id = p.user_id
        LEFT JOIN user_donation_stats s ON u.user_id = s.user_id
    """
    dim_user_df = pd.read_sql_query(dim_user_query, oltp_conn)
    
    # --- Dim Bridge ---
    dim_bridge_query = """
        SELECT 
            bridge_id, bridge_blood_group, bridge_gender, 
            status_of_bridge, quantity_required, frequency_in_days
        FROM bridges
    """
    dim_bridge_df = pd.read_sql_query(dim_bridge_query, oltp_conn)

    # --- Dim Date ---
    # Extract all unique dates from the donation events to create a date dimension
    ub_query = "SELECT last_bridge_donation_date FROM user_bridges WHERE last_bridge_donation_date IS NOT NULL"
    dates_df = pd.read_sql_query(ub_query, oltp_conn)
    
    # Parse dates and generate date attributes
    dates_df['date_parsed'] = pd.to_datetime(dates_df['last_bridge_donation_date'])
    dim_date_df = pd.DataFrame({
        'date_id': dates_df['date_parsed'].dt.strftime('%Y%m%d').astype(int), # e.g., 20250802
        'full_date': dates_df['date_parsed'].dt.date,
        'year': dates_df['date_parsed'].dt.year,
        'month': dates_df['date_parsed'].dt.month,
        'day': dates_df['date_parsed'].dt.day,
        'day_of_week': dates_df['date_parsed'].dt.day_name(),
        'quarter': dates_df['date_parsed'].dt.quarter
    }).drop_duplicates().sort_values('date_id')

    # ==========================================
    # EXTRACT & TRANSFORM: FACTS
    # ==========================================

    print("Transforming data into Fact tables...")

    # --- Fact Bridge Connections ---
    # This represents the transactional events of a user connecting to a bridge
    fact_connections_query = """
        SELECT 
            user_id AS dim_user_id, 
            bridge_id AS dim_bridge_id, 
            last_bridge_donation_date
        FROM user_bridges
        WHERE last_bridge_donation_date IS NOT NULL
    """
    fact_connections_df = pd.read_sql_query(fact_connections_query, oltp_conn)
    
    # Map the date to our date_id integer from the dim_date table
    fact_connections_df['last_bridge_donation_date'] = pd.to_datetime(fact_connections_df['last_bridge_donation_date'])
    fact_connections_df['dim_date_id'] = fact_connections_df['last_bridge_donation_date'].dt.strftime('%Y%m%d').astype(int)
    fact_connections_df = fact_connections_df.drop(columns=['last_bridge_donation_date'])
    
    # Add a metric column for aggregation (e.g., 1 connection = 1 unit of interaction)
    fact_connections_df['connection_count'] = 1

    # --- Fact Donor Metrics ---
    # A snapshot fact table containing the aggregated numerical scores and stats per user
    fact_metrics_query = """
        SELECT 
            u.user_id AS dim_user_id,
            u.reliability_score,
            s.donations_till_date,
            s.total_calls,
            s.calls_to_donations_ratio,
            s.cycle_of_donations
        FROM users u
        LEFT JOIN user_donation_stats s ON u.user_id = s.user_id
    """
    fact_metrics_df = pd.read_sql_query(fact_metrics_query, oltp_conn)

    # ==========================================
    # LOAD: Write to OLAP Database
    # ==========================================
    print("Loading data into OLAP database (Star Schema)...")
    
    # Dimensions
    dim_user_df.to_sql('dim_users', olap_conn, if_exists='replace', index=False)
    dim_bridge_df.to_sql('dim_bridges', olap_conn, if_exists='replace', index=False)
    dim_date_df.to_sql('dim_date', olap_conn, if_exists='replace', index=False)
    
    # Facts
    fact_connections_df.to_sql('fact_bridge_connections', olap_conn, if_exists='replace', index=False)
    fact_metrics_df.to_sql('fact_donor_metrics', olap_conn, if_exists='replace', index=False)

    print("OLAP Generation Complete. 'blood_donation_olap.db' is ready for analytics.")

    oltp_conn.close()
    olap_conn.close()

if __name__ == "__main__":
    create_olap_system()