import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import psycopg2
from psycopg2.extras import RealDictCursor
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Page configuration
st.set_page_config(
    page_title="Reactivation Campaign Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
    <style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .metric-container {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .section-header {
        font-size: 1.5rem;
        font-weight: bold;
        color: #2c3e50;
        margin-top: 2rem;
        margin-bottom: 1rem;
        border-bottom: 2px solid #1f77b4;
        padding-bottom: 0.5rem;
    }
    </style>
""", unsafe_allow_html=True)

# Database connection function
def get_db_connection():
    """Create database connection using environment variables"""
    try:
        conn = psycopg2.connect(
            host=os.getenv('DB_HOST'),
            database=os.getenv('DB_NAME'),
            user=os.getenv('DB_USER'),
            password=os.getenv('DB_PASSWORD'),
            port=os.getenv('DB_PORT', 5432)
        )
        return conn
    except Exception as e:
        st.error(f"Database connection failed: {str(e)}")
        return None

# Query functions with proper connection handling
@st.cache_data(ttl=3600)
def get_campaign_cohort():
    """Get the original 4,122 dormant users targeted on Nov 24th"""
    conn = get_db_connection()
    if not conn:
        return pd.DataFrame()
    
    try:
        query = """
        WITH all_feature_usage AS (
            SELECT user_id::TEXT AS user_id, DATE(created_at) AS activity_date, 'Spending' AS feature
            FROM budgets
            UNION ALL
            SELECT user_id::TEXT, DATE(created_at), 'Spending'
            FROM manual_and_external_transactions
            UNION ALL
            SELECT ip.user_id::TEXT, DATE(t.updated_at), 'Investment'
            FROM transactions t
            JOIN investment_plans ip ON ip.id = t.investment_plan_id
            WHERE t.status = 'success' AND t.provider_number != 'Flex Dollar'
            UNION ALL
            SELECT p.user_id::TEXT, DATE(t.updated_at), 'Savings'
            FROM transactions t
            JOIN plans p ON p.id = t.plan_id
            WHERE t.status = 'success' AND t.provider_number != 'Flex Dollar'
            UNION ALL
            SELECT "user"::TEXT AS user_id, DATE(created_at), 'Lady AI'
            FROM slack_message_dump
        ),
        users_ever AS (
            SELECT DISTINCT user_id
            FROM all_feature_usage
            WHERE DATE(activity_date) < '2025-08-24'
        ),
        users_last_3_months AS (
            SELECT DISTINCT user_id
            FROM all_feature_usage
            WHERE DATE(activity_date) >= '2025-08-24' AND DATE(activity_date) < '2025-11-24'
        )
        SELECT e.user_id
        FROM users_ever e
        LEFT JOIN users_last_3_months r ON e.user_id = r.user_id
        JOIN users u ON u.id::TEXT = e.user_id
        WHERE r.user_id IS NULL
          AND u.restricted = FALSE
          AND u.phone_number IS NOT NULL
        """
        
        df = pd.read_sql_query(query, conn)
        return df
    except Exception as e:
        st.error(f"Error fetching campaign cohort: {str(e)}")
        return pd.DataFrame()
    finally:
        if conn:
            conn.close()

@st.cache_data(ttl=1800)
def get_post_campaign_activity():
    """Get all activity after November 24th, 2025 for campaign cohort"""
    conn = get_db_connection()
    if not conn:
        return pd.DataFrame()
    
    try:
        # Get cohort and activity in a single query to avoid connection issues
        query = """
        WITH all_feature_usage AS (
            SELECT user_id::TEXT AS user_id, DATE(created_at) AS activity_date, 'Spending' AS feature
            FROM budgets
            UNION ALL
            SELECT user_id::TEXT, DATE(created_at), 'Spending'
            FROM manual_and_external_transactions
            UNION ALL
            SELECT ip.user_id::TEXT, DATE(t.updated_at), 'Investment'
            FROM transactions t
            JOIN investment_plans ip ON ip.id = t.investment_plan_id
            WHERE t.status = 'success' AND t.provider_number != 'Flex Dollar'
            UNION ALL
            SELECT p.user_id::TEXT, DATE(t.updated_at), 'Savings'
            FROM transactions t
            JOIN plans p ON p.id = t.plan_id
            WHERE t.status = 'success' AND t.provider_number != 'Flex Dollar'
            UNION ALL
            SELECT "user"::TEXT AS user_id, DATE(created_at), 'Lady AI'
            FROM slack_message_dump
        ),
        users_ever AS (
            SELECT DISTINCT user_id
            FROM all_feature_usage
            WHERE DATE(activity_date) < '2025-08-24'
        ),
        users_last_3_months AS (
            SELECT DISTINCT user_id
            FROM all_feature_usage
            WHERE DATE(activity_date) >= '2025-08-24' AND DATE(activity_date) < '2025-11-24'
        ),
        campaign_cohort AS (
            SELECT e.user_id
            FROM users_ever e
            LEFT JOIN users_last_3_months r ON e.user_id = r.user_id
            JOIN users u ON u.id::TEXT = e.user_id
            WHERE r.user_id IS NULL
              AND u.restricted = FALSE
              AND u.phone_number IS NOT NULL
        ),
        post_campaign_activity AS (
            SELECT user_id::TEXT AS user_id, DATE(created_at) AS activity_date, 'Spending' AS feature
            FROM budgets
            WHERE DATE(created_at) >= '2025-11-24'
            
            UNION ALL
            
            SELECT user_id::TEXT, DATE(created_at), 'Spending'
            FROM manual_and_external_transactions
            WHERE DATE(created_at) >= '2025-11-24'
            
            UNION ALL
            
            SELECT ip.user_id::TEXT, DATE(t.updated_at), 'Investment'
            FROM transactions t
            JOIN investment_plans ip ON ip.id = t.investment_plan_id
            WHERE t.status = 'success' 
              AND t.provider_number != 'Flex Dollar'
              AND DATE(t.updated_at) >= '2025-11-24'
            
            UNION ALL
            
            SELECT p.user_id::TEXT, DATE(t.updated_at), 'Savings'
            FROM transactions t
            JOIN plans p ON p.id = t.plan_id
            WHERE t.status = 'success' 
              AND t.provider_number != 'Flex Dollar'
              AND DATE(t.updated_at) >= '2025-11-24'
            
            UNION ALL
            
            SELECT "user"::TEXT AS user_id, DATE(created_at), 'Lady AI'
            FROM slack_message_dump
            WHERE DATE(created_at) >= '2025-11-24'
        )
        SELECT pca.*
        FROM post_campaign_activity pca
        INNER JOIN campaign_cohort cc ON pca.user_id = cc.user_id
        """
        
        df = pd.read_sql_query(query, conn)
        return df
    except Exception as e:
        st.error(f"Error fetching post-campaign activity: {str(e)}")
        import traceback
        st.error(traceback.format_exc())
        return pd.DataFrame()
    finally:
        if conn:
            conn.close()

@st.cache_data(ttl=1800)
def get_executive_summary():
    """Calculate executive summary metrics"""
    conn = get_db_connection()
    if not conn:
        return {}
    
    try:
        # Combined query to get both cohort count and activity in one go
        query = """
        WITH all_feature_usage AS (
            SELECT user_id::TEXT AS user_id, DATE(created_at) AS activity_date, 'Spending' AS feature
            FROM budgets
            UNION ALL
            SELECT user_id::TEXT, DATE(created_at), 'Spending'
            FROM manual_and_external_transactions
            UNION ALL
            SELECT ip.user_id::TEXT, DATE(t.updated_at), 'Investment'
            FROM transactions t
            JOIN investment_plans ip ON ip.id = t.investment_plan_id
            WHERE t.status = 'success' AND t.provider_number != 'Flex Dollar'
            UNION ALL
            SELECT p.user_id::TEXT, DATE(t.updated_at), 'Savings'
            FROM transactions t
            JOIN plans p ON p.id = t.plan_id
            WHERE t.status = 'success' AND t.provider_number != 'Flex Dollar'
            UNION ALL
            SELECT "user"::TEXT AS user_id, DATE(created_at), 'Lady AI'
            FROM slack_message_dump
        ),
        users_ever AS (
            SELECT DISTINCT user_id
            FROM all_feature_usage
            WHERE DATE(activity_date) < '2025-08-24'
        ),
        users_last_3_months AS (
            SELECT DISTINCT user_id
            FROM all_feature_usage
            WHERE DATE(activity_date) >= '2025-08-24' AND DATE(activity_date) < '2025-11-24'
        ),
        campaign_cohort AS (
            SELECT e.user_id
            FROM users_ever e
            LEFT JOIN users_last_3_months r ON e.user_id = r.user_id
            JOIN users u ON u.id::TEXT = e.user_id
            WHERE r.user_id IS NULL
              AND u.restricted = FALSE
              AND u.phone_number IS NOT NULL
        ),
        post_campaign_activity AS (
            SELECT user_id::TEXT AS user_id, DATE(created_at) AS activity_date, 'Spending' AS feature
            FROM budgets
            WHERE DATE(created_at) >= '2025-11-24'
            
            UNION ALL
            
            SELECT user_id::TEXT, DATE(created_at), 'Spending'
            FROM manual_and_external_transactions
            WHERE DATE(created_at) >= '2025-11-24'
            
            UNION ALL
            
            SELECT ip.user_id::TEXT, DATE(t.updated_at), 'Investment'
            FROM transactions t
            JOIN investment_plans ip ON ip.id = t.investment_plan_id
            WHERE t.status = 'success' 
              AND t.provider_number != 'Flex Dollar'
              AND DATE(t.updated_at) >= '2025-11-24'
            
            UNION ALL
            
            SELECT p.user_id::TEXT, DATE(t.updated_at), 'Savings'
            FROM transactions t
            JOIN plans p ON p.id = t.plan_id
            WHERE t.status = 'success' 
              AND t.provider_number != 'Flex Dollar'
              AND DATE(t.updated_at) >= '2025-11-24'
            
            UNION ALL
            
            SELECT "user"::TEXT AS user_id, DATE(created_at), 'Lady AI'
            FROM slack_message_dump
            WHERE DATE(created_at) >= '2025-11-24'
        ),
        cohort_activity AS (
            SELECT pca.*
            FROM post_campaign_activity pca
            INNER JOIN campaign_cohort cc ON pca.user_id = cc.user_id
        ),
        user_first_activation AS (
            SELECT 
                user_id,
                MIN(activity_date) AS first_reactivation_date,
                COUNT(DISTINCT activity_date) AS active_days
            FROM cohort_activity
            GROUP BY user_id
        ),
        feature_popularity AS (
            SELECT feature, COUNT(*) AS cnt
            FROM cohort_activity
            GROUP BY feature
            ORDER BY cnt DESC
            LIMIT 1
        )
        SELECT 
            (SELECT COUNT(DISTINCT user_id) FROM campaign_cohort) AS total_targeted,
            (SELECT COUNT(DISTINCT user_id) FROM cohort_activity) AS reactivated_users,
            (SELECT COALESCE(AVG(active_days), 0) FROM user_first_activation) AS avg_active_days,
            (SELECT COALESCE(feature, 'N/A') FROM feature_popularity) AS most_popular_feature,
            (SELECT COUNT(*) FROM user_first_activation WHERE first_reactivation_date <= '2025-12-01') AS week_1_reactivations,
            (SELECT COUNT(*) FROM user_first_activation 
             WHERE first_reactivation_date > '2025-12-01' 
             AND first_reactivation_date <= '2025-12-15') AS week_2_3_reactivations
        """
        
        result = pd.read_sql_query(query, conn)
        
        if result.empty:
            return {
                'total_targeted': 0,
                'reactivated_users': 0,
                'reactivation_rate': 0.0,
                'avg_active_days': 0.0,
                'most_popular_feature': 'N/A',
                'week_1_reactivations': 0,
                'week_2_3_reactivations': 0,
                'still_dormant': 0
            }
        
        row = result.iloc[0]
        total_targeted = int(row['total_targeted']) if pd.notna(row['total_targeted']) else 0
        reactivated_users = int(row['reactivated_users']) if pd.notna(row['reactivated_users']) else 0
        reactivation_rate = (reactivated_users / total_targeted * 100) if total_targeted > 0 else 0.0
        
        return {
            'total_targeted': total_targeted,
            'reactivated_users': reactivated_users,
            'reactivation_rate': reactivation_rate,
            'avg_active_days': float(row['avg_active_days']) if pd.notna(row['avg_active_days']) else 0.0,
            'most_popular_feature': row['most_popular_feature'] if pd.notna(row['most_popular_feature']) else 'N/A',
            'week_1_reactivations': int(row['week_1_reactivations']) if pd.notna(row['week_1_reactivations']) else 0,
            'week_2_3_reactivations': int(row['week_2_3_reactivations']) if pd.notna(row['week_2_3_reactivations']) else 0,
            'still_dormant': total_targeted - reactivated_users
        }
    except Exception as e:
        st.error(f"Error calculating executive summary: {str(e)}")
        import traceback
        st.error(traceback.format_exc())
        return {
            'total_targeted': 0,
            'reactivated_users': 0,
            'reactivation_rate': 0.0,
            'avg_active_days': 0.0,
            'most_popular_feature': 'N/A',
            'week_1_reactivations': 0,
            'week_2_3_reactivations': 0,
            'still_dormant': 0
        }
    finally:
        if conn:
            conn.close()

# Main Dashboard
def main():
    st.markdown('<div class="main-header">🎯 Reactivation Campaign Dashboard</div>', unsafe_allow_html=True)
    st.markdown("**Campaign Start Date:** November 24, 2025 (Afternoon) | **Target:** Dormant Users (4,122)")
    
    # Sidebar filters
    st.sidebar.header("🔧 Filters & Options")
    refresh_data = st.sidebar.button("🔄 Refresh Data", use_container_width=True)
    
    if refresh_data:
        st.cache_data.clear()
        st.rerun()
    
    date_range = st.sidebar.date_input(
        "Select Date Range",
        value=(datetime(2025, 11, 24), datetime.now()),
        min_value=datetime(2025, 11, 24),
        max_value=datetime.now()
    )
    
    # Load data
    with st.spinner("Loading campaign data..."):
        summary = get_executive_summary()
        activity_df = get_post_campaign_activity()
    
    if not summary:
        st.error("Unable to load campaign data. Please check database connection.")
        return
    
    # Executive Summary Section
    st.markdown('<div class="section-header">📈 Executive Summary</div>', unsafe_allow_html=True)
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            label="Total Targeted Users",
            value=f"{summary.get('total_targeted', 0):,}",
            delta=None
        )
    
    with col2:
        st.metric(
            label="Reactivated Users",
            value=f"{summary.get('reactivated_users', 0):,}",
            delta=f"{summary.get('reactivation_rate', 0):.1f}%"
        )
    
    with col3:
        st.metric(
            label="Avg Active Days",
            value=f"{summary.get('avg_active_days', 0):.1f}",
            delta="per user"
        )
    
    with col4:
        st.metric(
            label="Most Popular Feature",
            value=summary.get('most_popular_feature', 'N/A'),
            delta=None
        )
    
    # Reactivation Progress
    st.markdown('<div class="section-header">📊 Reactivation Progress</div>', unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    
    with col1:
        # Reactivation funnel
        funnel_data = pd.DataFrame({
            'Stage': ['Targeted', 'Reactivated', 'Still Dormant'],
            'Count': [
                summary.get('total_targeted', 0),
                summary.get('reactivated_users', 0),
                summary.get('still_dormant', 0)
            ]
        })
        
        fig_funnel = go.Figure(go.Funnel(
            y=funnel_data['Stage'],
            x=funnel_data['Count'],
            textinfo="value+percent initial",
            marker={"color": ["#1f77b4", "#2ca02c", "#d62728"]}
        ))
        fig_funnel.update_layout(title="Campaign Funnel", height=400)
        st.plotly_chart(fig_funnel, use_container_width=True)
    
    with col2:
        # Reactivation by timeframe
        time_data = pd.DataFrame({
            'Period': ['Week 1\n(Nov 24-Dec 1)', 'Week 2-3\n(Dec 2-15)', 'After Week 3'],
            'Reactivations': [
                summary.get('week_1_reactivations', 0),
                summary.get('week_2_3_reactivations', 0),
                summary.get('reactivated_users', 0) - summary.get('week_1_reactivations', 0) - summary.get('week_2_3_reactivations', 0)
            ]
        })
        
        fig_time = px.bar(
            time_data,
            x='Period',
            y='Reactivations',
            title='Reactivations by Time Period',
            color='Reactivations',
            color_continuous_scale='blues'
        )
        fig_time.update_layout(height=400, showlegend=False)
        st.plotly_chart(fig_time, use_container_width=True)
    
    # Feature Analysis
    if not activity_df.empty:
        st.markdown('<div class="section-header">🎯 Feature Engagement Analysis</div>', unsafe_allow_html=True)
        
        col1, col2 = st.columns(2)
        
        with col1:
            # Feature usage distribution
            feature_counts = activity_df['feature'].value_counts().reset_index()
            feature_counts.columns = ['Feature', 'Engagements']
            
            fig_features = px.bar(
                feature_counts,
                x='Feature',
                y='Engagements',
                title='Total Engagements by Feature',
                color='Engagements',
                color_continuous_scale='viridis'
            )
            fig_features.update_layout(height=400, showlegend=False)
            st.plotly_chart(fig_features, use_container_width=True)
        
        with col2:
            # Unique users per feature
            feature_users = activity_df.groupby('feature')['user_id'].nunique().reset_index()
            feature_users.columns = ['Feature', 'Unique Users']
            
            fig_users = px.pie(
                feature_users,
                values='Unique Users',
                names='Feature',
                title='Unique Users per Feature'
            )
            fig_users.update_layout(height=400)
            st.plotly_chart(fig_users, use_container_width=True)
        
        # Daily activity trend
        st.markdown('<div class="section-header">📅 Daily Activity Trend</div>', unsafe_allow_html=True)
        
        daily_activity = activity_df.groupby('activity_date').agg({
            'user_id': 'nunique',
            'feature': 'count'
        }).reset_index()
        daily_activity.columns = ['Date', 'Unique Users', 'Total Activities']
        daily_activity['Date'] = pd.to_datetime(daily_activity['Date'])
        
        fig_daily = go.Figure()
        fig_daily.add_trace(go.Scatter(
            x=daily_activity['Date'],
            y=daily_activity['Unique Users'],
            mode='lines+markers',
            name='Unique Users',
            line=dict(color='#1f77b4', width=2)
        ))
        fig_daily.add_trace(go.Scatter(
            x=daily_activity['Date'],
            y=daily_activity['Total Activities'],
            mode='lines+markers',
            name='Total Activities',
            line=dict(color='#2ca02c', width=2),
            yaxis='y2'
        ))
        
        fig_daily.update_layout(
            title='Daily Activity Trend',
            xaxis_title='Date',
            yaxis_title='Unique Users',
            yaxis2=dict(
                title='Total Activities',
                overlaying='y',
                side='right'
            ),
            height=400,
            hovermode='x unified'
        )
        st.plotly_chart(fig_daily, use_container_width=True)
        
        # User segments
        st.markdown('<div class="section-header">👥 User Segments</div>', unsafe_allow_html=True)
        
        # Calculate user engagement levels
        user_activity = activity_df.groupby('user_id').agg({
            'activity_date': ['min', 'max', 'nunique']
        }).reset_index()
        user_activity.columns = ['user_id', 'first_date', 'last_date', 'active_days']
        user_activity['first_date'] = pd.to_datetime(user_activity['first_date'])
        user_activity['last_date'] = pd.to_datetime(user_activity['last_date'])
        
        def categorize_engagement(row):
            days_since_first = (datetime.now() - row['first_date']).days
            days_since_last = (datetime.now() - row['last_date']).days
            
            if row['first_date'] <= pd.Timestamp('2025-12-01') and days_since_last <= 7:
                return 'Sustained Active'
            elif days_since_last <= 7:
                return 'Recently Reactivated'
            elif days_since_first >= 30 and days_since_last > 7:
                return 'Re-Dormant'
            else:
                return 'Recently Reactivated'
        
        user_activity['segment'] = user_activity.apply(categorize_engagement, axis=1)
        
        segment_counts = user_activity['segment'].value_counts().reset_index()
        segment_counts.columns = ['Segment', 'Count']
        
        col1, col2 = st.columns(2)
        
        with col1:
            fig_segments = px.pie(
                segment_counts,
                values='Count',
                names='Segment',
                title='User Engagement Segments',
                color='Segment',
                color_discrete_map={
                    'Sustained Active': '#2ca02c',
                    'Recently Reactivated': '#1f77b4',
                    'Re-Dormant': '#d62728'
                }
            )
            st.plotly_chart(fig_segments, use_container_width=True)
        
        with col2:
            st.markdown("### Segment Definitions")
            st.markdown("""
            - **Sustained Active**: Reactivated in first week & active in last 7 days
            - **Recently Reactivated**: Active within last 7 days
            - **Re-Dormant**: Reactivated but inactive for 7+ days
            """)
            
            for _, row in segment_counts.iterrows():
                percentage = (row['Count'] / len(user_activity)) * 100
                st.metric(
                    label=row['Segment'],
                    value=f"{row['Count']:,} users",
                    delta=f"{percentage:.1f}%"
                )
    
    else:
        st.info("No post-campaign activity detected yet. Users may need more time to respond to the campaign.")
    
    # Download section
    st.markdown('<div class="section-header">📥 Export Data</div>', unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    
    with col1:
        if not activity_df.empty:
            csv = activity_df.to_csv(index=False)
            st.download_button(
                label="Download Activity Data (CSV)",
                data=csv,
                file_name=f"reactivation_activity_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True
            )
    
    with col2:
        summary_df = pd.DataFrame([summary])
        summary_csv = summary_df.to_csv(index=False)
        st.download_button(
            label="Download Summary Report (CSV)",
            data=summary_csv,
            file_name=f"reactivation_summary_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True
        )
    
    # Footer
    st.markdown("---")
    st.markdown(
        f"**Last Updated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | "
        f"**Campaign Duration:** {(datetime.now() - datetime(2025, 11, 24)).days} days"
    )

if __name__ == "__main__":
    main()