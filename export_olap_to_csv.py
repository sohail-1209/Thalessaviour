import sqlite3
import pandas as pd

def export_to_csv():
    # 1. Connect to the OLAP database
    db_path = 'blood_donation_olap.db'
    conn = sqlite3.connect(db_path)
    
    print(f"Connected to {db_path}. Executing extraction query...")

    # 2. Write the denormalization query
    # We start with the users dimension as our base to ensure we capture all donors,
    # even those who haven't made a bridge connection yet.
    query = """
        SELECT 
            -- User Dimension Data
            u.user_id, u.blood_group as user_blood_group, u.gender as user_gender, 
            u.city, u.area, u.donor_type, u.registration_date, u.status as user_status, 
            u.user_donation_active_status, u.has_chronic_conditions, 
            u.transportation_mode, u.preferred_frequency, u.eligibility_status,
            
            -- Donor Metrics (Fact)
            m.reliability_score, m.donations_till_date, m.total_calls, 
            m.calls_to_donations_ratio, m.cycle_of_donations,
            
            -- Bridge Connections (Fact)
            c.dim_bridge_id as bridge_id,
            c.connection_count,
            
            -- Bridge Dimension Data
            b.bridge_blood_group, b.bridge_gender, b.status_of_bridge, 
            b.quantity_required, b.frequency_in_days as bridge_frequency_days,
            
            -- Date Dimension Data (When the connection happened)
            d.full_date as connection_date, d.year as connection_year, 
            d.month as connection_month, d.day_of_week as connection_day_of_week, 
            d.quarter as connection_quarter
            
        FROM dim_users u
        
        -- Join the metrics directly to the user
        LEFT JOIN fact_donor_metrics m ON u.user_id = m.dim_user_id
        
        -- Join the transactional connections to the user
        LEFT JOIN fact_bridge_connections c ON u.user_id = c.dim_user_id
        
        -- Join the bridge dimension to the transaction
        LEFT JOIN dim_bridges b ON c.dim_bridge_id = b.bridge_id
        
        -- Join the date dimension to the transaction
        LEFT JOIN dim_date d ON c.dim_date_id = d.date_id
    """

    # 3. Load the results into a Pandas DataFrame
    try:
        df = pd.read_sql_query(query, conn)
        print(f"Data successfully extracted. Total rows retrieved: {len(df)}")
        
        # 4. Export to CSV
        output_filename = 'comprehensive_blood_donation_data.csv'
        df.to_csv(output_filename, index=False)
        print(f"Data successfully written to '{output_filename}'!")
        
    except Exception as e:
        print(f"An error occurred during extraction: {e}")
        
    finally:
        # Always close the connection
        conn.close()

if __name__ == "__main__":
    export_to_csv()