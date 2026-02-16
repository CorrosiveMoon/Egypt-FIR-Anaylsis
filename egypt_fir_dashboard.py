import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np
import json
from pathlib import Path
from datetime import datetime

# Page configuration
st.set_page_config(
    page_title="Egyptian FIR Traffic Dashboard",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
    <style>
    .main-header {
        font-size: 3rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        font-size: 1.2rem;
        color: #666;
        text-align: center;
        margin-bottom: 2rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 20px;
        border-radius: 10px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    </style>
""", unsafe_allow_html=True)

# Load data with caching
@st.cache_data
def load_data():
    """Load all CSV files and snapshot data"""
    data = {}
    try:
        # Load CSV files
        data['corridors'] = pd.read_csv('egypt_fir_top_corridors.csv')
        data['hourly'] = pd.read_csv('egypt_fir_hourly_stats.csv')
        data['flows'] = pd.read_csv('egypt_fir_entry_exit_flows.csv', index_col=0)
        data['corridor_types'] = pd.read_csv('egypt_fir_corridor_types.csv')
        data['corridor_efficiency'] = pd.read_csv('egypt_fir_corridor_efficiency.csv')
        data['route_efficiency'] = pd.read_csv('egypt_fir_route_efficiency.csv')
        data['airlines'] = pd.read_csv('egypt_fir_airline_stats.csv')
        data['fleet_mix'] = pd.read_csv('egypt_fir_fleet_mix_by_route.csv', index_col=0)
        
        # Load snapshot data for time series and spatial analysis
        snapshots_dir = Path('historic_egypt/snapshots')
        if snapshots_dir.exists():
            snapshots = []
            for file in sorted(snapshots_dir.glob('*.json')):
                try:
                    with open(file, 'r') as f:
                        snapshot_data = json.load(f)
                        # Extract timestamp from filename
                        filename = file.stem
                        parts = filename.split('_')
                        date_str = parts[-2]
                        time_str = parts[-1]
                        snapshot_time = datetime.strptime(f"{date_str}_{time_str}", "%Y%m%d_%H%M")
                        
                        flights = snapshot_data['data'] if isinstance(snapshot_data, dict) and 'data' in snapshot_data else snapshot_data
                        snapshots.append({
                            'timestamp': snapshot_time,
                            'count': len(flights),
                            'flights': flights
                        })
                except Exception as e:
                    continue
            
            # Create time series DataFrame
            if snapshots:
                data['snapshots'] = pd.DataFrame([
                    {'timestamp': s['timestamp'], 'count': s['count']} 
                    for s in snapshots
                ])
                data['snapshots']['timestamp'] = pd.to_datetime(data['snapshots']['timestamp'])
                data['snapshots'] = data['snapshots'].sort_values('timestamp')
                
                # Create detailed flight records
                all_flights = []
                for s in snapshots:
                    for flight in s['flights']:
                        all_flights.append({
                            'snapshot_time': s['timestamp'],
                            'hex': flight.get('hex'),
                            'callsign': flight.get('callsign'),
                            'lat': flight.get('lat'),
                            'lon': flight.get('lon'),
                            'alt': flight.get('alt'),
                            'gspeed': flight.get('gspeed'),
                            'aircraft_type': flight.get('type'),
                            'origin': flight.get('orig_iata'),
                            'destination': flight.get('dest_iata')
                        })
                data['flight_records'] = pd.DataFrame(all_flights)
                data['flight_records']['snapshot_time'] = pd.to_datetime(data['flight_records']['snapshot_time'])
                
                # Process Cairo airport traffic
                cairo_flights = data['flight_records'][
                    (data['flight_records']['origin'] == 'CAI') | 
                    (data['flight_records']['destination'] == 'CAI')
                ].copy()
                
                cairo_flights['is_arrival'] = cairo_flights['destination'] == 'CAI'
                cairo_flights['is_departure'] = cairo_flights['origin'] == 'CAI'
                
                data['cairo_arrivals'] = cairo_flights[cairo_flights['is_arrival']]
                data['cairo_departures'] = cairo_flights[cairo_flights['is_departure']]
                
    except Exception as e:
        st.error(f"Error loading data: {e}")
    return data

# Load all data
data = load_data()

# Header
st.markdown('<h1 class="main-header">✈️ Egyptian FIR Traffic Analysis Dashboard</h1>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">Comprehensive analysis of air traffic over Egyptian airspace (April 17-24, 2025)</p>', unsafe_allow_html=True)

# Sidebar
st.sidebar.title("📊 Dashboard Navigation")
page = st.sidebar.radio(
    "Select Section:",
    ["Overview", "Traffic Patterns", "Corridors & Routes", "Airlines & Fleet", "Cairo Airport Traffic"]
)

st.sidebar.markdown("---")
st.sidebar.info("""
**Data Coverage:**
- 7 days of historic data
- 505 snapshots
- 37,533 flight records
- 2,818 unique aircraft
- Egyptian FIR (22°N-32°N, 25°E-37°E)
""")

# ==================== OVERVIEW PAGE ====================
if page == "Overview":
    st.header("📈 Executive Summary")
    
    # Key Metrics Row
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if 'flight_records' in data:
            total_flights = data['flight_records']['hex'].nunique()
        else:
            total_flights = 2818
        
        st.metric(
            label="Total Flights Analyzed",
            value=f"{total_flights:,}",
            help="Unique aircraft tracked over the 7-day period"
        )
    
    with col2:
        top_corridor = data['corridors'].iloc[0]
        st.metric(
            label="Busiest Flight Corridor",
            value=top_corridor['route'],
            delta=f"{top_corridor['unique_flights']} flights",
            help="Most frequently used route through Egyptian FIR"
        )
    
    with col3:
        top_airline = data['airlines'].iloc[0]
        st.metric(
            label="Top Airline Operating",
            value=top_airline['airline_name'],
            delta=f"{int(top_airline['total_flights'])} flights",
            help="Airline with most flights through Egyptian FIR"
        )
    
    st.markdown("---")
    
    # Aircraft count over time (20-minute intervals)
    st.subheader("✈️ Aircraft Count Over Time (20-minute intervals)")
    
    if 'snapshots' in data:
        fig = go.Figure()
        
        fig.add_trace(go.Scatter(
            x=data['snapshots']['timestamp'],
            y=data['snapshots']['count'],
            mode='lines+markers',
            name='Aircraft Count',
            line=dict(color='#1f77b4', width=2),
            marker=dict(size=3),
            hovertemplate='<b>Time:</b> %{x}<br><b>Aircraft:</b> %{y}<extra></extra>'
        ))
        
        fig.update_layout(
            height=400,
            xaxis_title="Date/Time (UTC)",
            yaxis_title="Number of Aircraft",
            hovermode='x unified',
            template="plotly_white"
        )
        
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Loading snapshot data for time series visualization...")
    
    st.markdown("---")
    
    # Daily aircraft count statistics with toggle
    st.subheader("📊 Aircraft Count Statistics")
    
    view_type = st.radio(
        "Select View:",
        ["Daily Statistics", "Hourly Traffic Profile"],
        horizontal=True,
        key="overview_view_toggle"
    )
    
    if view_type == "Daily Statistics":
        if 'snapshots' in data:
            daily_stats = data['snapshots'].copy()
            daily_stats['date'] = daily_stats['timestamp'].dt.date
            
            daily_summary = daily_stats.groupby('date')['count'].agg([
                ('avg', 'mean'),
                ('min', 'min'),
                ('max', 'max'),
                ('std', 'std')
            ]).reset_index()
            
            # Add day of week
            daily_summary['day_name'] = pd.to_datetime(daily_summary['date']).dt.day_name()
            
            fig = go.Figure()
            
            # Add mean line
            fig.add_trace(go.Scatter(
                x=daily_summary['date'],
                y=daily_summary['avg'],
                name='Average',
                mode='lines+markers',
                line=dict(color='#1f77b4', width=3),
                marker=dict(size=10),
                text=daily_summary['day_name'],
                hovertemplate='<b>%{text}</b><br>Avg: %{y:.1f}<extra></extra>'
            ))
            
            # Add max/min range as area
            fig.add_trace(go.Scatter(
                x=daily_summary['date'],
                y=daily_summary['max'],
                name='Max',
                mode='lines',
                line=dict(color='#ff7f0e', width=2, dash='dot'),
                showlegend=True
            ))
            
            fig.add_trace(go.Scatter(
                x=daily_summary['date'],
                y=daily_summary['min'],
                name='Min',
                mode='lines',
                line=dict(color='#2ca02c', width=2, dash='dot'),
                fill='tonexty',
                fillcolor='rgba(31, 119, 180, 0.1)',
                showlegend=True
            ))
            
            fig.update_layout(
                height=450,
                xaxis_title="Date",
                yaxis_title="Aircraft Count",
                hovermode='x unified',
                template="plotly_white",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Display statistics table
            display_summary = daily_summary.copy()
            display_summary['date'] = display_summary['date'].astype(str)
            display_summary = display_summary[['date', 'day_name', 'avg', 'min', 'max', 'std']]
            display_summary.columns = ['Date', 'Day', 'Average', 'Minimum', 'Maximum', 'Std Dev']
            display_summary[['Average', 'Std Dev']] = display_summary[['Average', 'Std Dev']].round(1)
            
            st.dataframe(display_summary, use_container_width=True, hide_index=True, height=350)
        else:
            st.info("Daily statistics will be available once snapshot data loads")
    
    else:  # Hourly Traffic Profile
        fig = go.Figure()
        
        # Add mean line with error band
        fig.add_trace(go.Scatter(
            x=data['hourly']['hour'],
            y=data['hourly']['mean'],
            name='Average',
            line=dict(color='#1f77b4', width=3),
            mode='lines+markers',
            marker=dict(size=6)
        ))
        
        # Add std dev band
        fig.add_trace(go.Scatter(
            x=data['hourly']['hour'],
            y=data['hourly']['mean'] + data['hourly']['std'],
            mode='lines',
            line=dict(width=0),
            showlegend=False,
            hoverinfo='skip'
        ))
        
        fig.add_trace(go.Scatter(
            x=data['hourly']['hour'],
            y=data['hourly']['mean'] - data['hourly']['std'],
            mode='lines',
            line=dict(width=0),
            fillcolor='rgba(31, 119, 180, 0.2)',
            fill='tonexty',
            name='±1 Std Dev',
            showlegend=True
        ))
        
        # Add max/min
        fig.add_trace(go.Scatter(
            x=data['hourly']['hour'],
            y=data['hourly']['max'],
            name='Maximum',
            line=dict(color='#ff7f0e', width=2, dash='dot'),
            mode='lines'
        ))
        
        fig.add_trace(go.Scatter(
            x=data['hourly']['hour'],
            y=data['hourly']['min'],
            name='Minimum',
            line=dict(color='#2ca02c', width=2, dash='dot'),
            mode='lines'
        ))
        
        fig.update_xaxes(title_text="Hour of Day (UTC)", dtick=1)
        fig.update_yaxes(title_text="Number of Aircraft")
        fig.update_layout(
            height=450,
            hovermode='x unified',
            template="plotly_white",
            showlegend=True,
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        
        st.plotly_chart(fig, use_container_width=True)
    
    st.markdown("---")
    
    # Top 10 airlines by flights
    st.subheader("🏆 Top 10 Airlines by Flight Count")
    
    top_10_airlines = data['airlines'].head(10)
    
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        y=top_10_airlines['airline_name'],
        x=top_10_airlines['total_flights'],
        orientation='h',
        marker=dict(
            color=top_10_airlines['total_flights'],
            colorscale='Blues',
            showscale=True,
            colorbar=dict(title="Flights")
        ),
        text=top_10_airlines['total_flights'].astype(int),
        textposition='auto',
        hovertemplate='<b>%{y}</b><br>Flights: %{x}<br>Avg Altitude: %{customdata[0]:,.0f} ft<extra></extra>',
        customdata=top_10_airlines[['avg_cruise_altitude_ft']].values
    ))
    
    fig.update_layout(
        height=500,
        xaxis_title="Number of Flights",
        yaxis_title="",
        template="plotly_white",
        yaxis=dict(autorange="reversed")
    )
    
    st.plotly_chart(fig, use_container_width=True)

# ==================== TRAFFIC PATTERNS PAGE ====================
elif page == "Traffic Patterns":
    st.header("📊 Traffic Patterns Analysis")
    
    # Peak hours analysis
    st.subheader("⏰ Peak & Off-Peak Hours")
    
    peak_hour = data['hourly']['mean'].idxmax()
    off_peak_hour = data['hourly']['mean'].idxmin()
    peak_value = data['hourly']['mean'].max()
    off_peak_value = data['hourly']['mean'].min()
    
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Peak Hour", f"{peak_hour}:00 UTC", f"{peak_value:.0f} aircraft")
    with col2:
        st.metric("Off-Peak Hour", f"{off_peak_hour}:00 UTC", f"{off_peak_value:.0f} aircraft")
    with col3:
        variation = ((peak_value - off_peak_value) / off_peak_value * 100)
        st.metric("Peak Variation", f"{variation:.0f}%", "vs off-peak")
    
    st.markdown("---")
    
    # Detailed hourly statistics
    st.subheader("📈 Hourly Traffic Statistics")
    
    # Create figure with secondary y-axis
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    
    # Add mean line
    fig.add_trace(
        go.Scatter(
            x=data['hourly']['hour'],
            y=data['hourly']['mean'],
            name='Average',
            line=dict(color='#1f77b4', width=3),
            mode='lines+markers'
        ),
        secondary_y=False,
    )
    
    # Add confidence interval (mean ± std)
    fig.add_trace(
        go.Scatter(
            x=data['hourly']['hour'],
            y=data['hourly']['mean'] + data['hourly']['std'],
            mode='lines',
            line=dict(width=0),
            showlegend=False,
            hoverinfo='skip'
        ),
        secondary_y=False,
    )
    
    fig.add_trace(
        go.Scatter(
            x=data['hourly']['hour'],
            y=data['hourly']['mean'] - data['hourly']['std'],
            mode='lines',
            line=dict(width=0),
            fillcolor='rgba(31, 119, 180, 0.2)',
            fill='tonexty',
            showlegend=False,
            name='Std Dev Range'
        ),
        secondary_y=False,
    )
    
    # Add max/min
    fig.add_trace(
        go.Scatter(
            x=data['hourly']['hour'],
            y=data['hourly']['max'],
            name='Maximum',
            line=dict(color='#ff7f0e', width=2, dash='dot'),
            mode='lines'
        ),
        secondary_y=False,
    )
    
    fig.add_trace(
        go.Scatter(
            x=data['hourly']['hour'],
            y=data['hourly']['min'],
            name='Minimum',
            line=dict(color='#2ca02c', width=2, dash='dot'),
            mode='lines'
        ),
        secondary_y=False,
    )
    
    # Update layout
    fig.update_xaxes(title_text="Hour of Day (UTC)", dtick=1)
    fig.update_yaxes(title_text="Number of Aircraft", secondary_y=False)
    fig.update_layout(
        height=500,
        hovermode='x unified',
        template="plotly_white",
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    
    st.plotly_chart(fig, use_container_width=True)
    
    st.markdown("---")
    
    # Hourly statistics table
    st.subheader("📋 Detailed Hourly Breakdown")
    
    hourly_display = data['hourly'].copy()
    hourly_display['hour'] = hourly_display['hour'].apply(lambda x: f"{x:02d}:00 UTC")
    hourly_display = hourly_display.rename(columns={
        'hour': 'Hour',
        'mean': 'Average',
        'std': 'Std Dev',
        'min': 'Minimum',
        'max': 'Maximum'
    })
    hourly_display = hourly_display.round(1)
    
    st.dataframe(
        hourly_display,
        use_container_width=True,
        hide_index=True,
        height=400
    )

# ==================== CORRIDORS & ROUTES PAGE ====================
elif page == "Corridors & Routes":
    st.header("🛣️ Corridors & Routes Analysis")
    
    # Entry/Exit Points Visualization
    st.subheader("📍 FIR Entry & Exit Points")
    
    # Create tabs for different visualizations
    tab1, tab2, tab3, tab4 = st.tabs(["Entry Points", "Exit Points", "Combined View", "DBSCAN Clustering"])
    
    with tab1:
        st.write("**Entry Points:** Aircraft entering Egyptian FIR")
        col1, col2 = st.columns([3, 1])
        with col1:
            try:
                st.image("visualisations/entry_points.png", use_container_width=True)
            except:
                st.info("Entry points visualization not available. Run the notebook to generate images.")
        with col2:
            st.metric("Entry Point Clusters", "16", help="Identified via DBSCAN")
            st.metric("Total Entry Points", "2,590")
    
    with tab2:
        st.write("**Exit Points:** Aircraft leaving Egyptian FIR")
        col1, col2 = st.columns([3, 1])
        with col1:
            try:
                st.image("visualisations/exit_points.png", use_container_width=True)
            except:
                st.info("Exit points visualization not available. Run the notebook to generate images.")
        with col2:
            st.metric("Exit Point Clusters", "18", help="Identified via DBSCAN")
            st.metric("Total Exit Points", "2,590")
    
    with tab3:
        st.write("**Combined Entry & Exit Points**")
        try:
            st.image("visualisations/entry_exit_combined.png", use_container_width=True)
        except:
            st.info("Combined visualization not available. Run the notebook to generate images.")
    
    with tab4:
        st.write("**DBSCAN Clustering Analysis**")
        st.write("Entry and exit point clusters identified using DBSCAN density-based clustering algorithm")
        try:
            st.image("visualisations/dbscan_entry_exit_points.png", use_container_width=True)
        except:
            st.info("DBSCAN clustering visualization not available. Run the notebook to generate images.")
    
    st.markdown("---")
    
    # Entry-Exit Flow Matrix
    st.subheader("🔄 Entry-Exit Flow Matrix")
    
    flows_matrix = data['flows'].copy()
    
    # Remove 'All' row and column if present
    if 'All' in flows_matrix.index:
        flows_matrix = flows_matrix.drop('All')
    if 'All' in flows_matrix.columns:
        flows_matrix = flows_matrix.drop('All', axis=1)
    
    fig_flow = px.imshow(
        flows_matrix,
        labels=dict(x="Exit Region", y="Entry Region", color="Flight Count"),
        x=flows_matrix.columns,
        y=flows_matrix.index,
        color_continuous_scale="Blues",
        text_auto=True,
        aspect="auto"
    )
    fig_flow.update_layout(
        height=500,
        template="plotly_white",
        title="Flight Flow Patterns Across Egyptian FIR Regions"
    )
    st.plotly_chart(fig_flow, use_container_width=True)
    
    # Show dominant flow
    flows_no_diag = flows_matrix.copy()
    np.fill_diagonal(flows_no_diag.values, 0)
    max_flow = flows_no_diag.max().max()
    max_flow_idx = flows_no_diag.stack().idxmax()
    
    st.info(f"**Dominant Flow:** {max_flow_idx[0]} → {max_flow_idx[1]} with {int(max_flow)} flights")
    
    st.markdown("---")
    
    # Busiest Corridors
    st.subheader("🛫 Top Busiest Corridors")
    
    num_corridors = st.slider("Number of corridors to display:", 5, 30, 20)
    
    top_corridors = data['corridors'].head(num_corridors)
    
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        y=top_corridors['route'],
        x=top_corridors['unique_flights'],
        orientation='h',
        marker=dict(
            color=top_corridors['unique_flights'],
            colorscale='Viridis',
            showscale=True,
            colorbar=dict(title="Flights")
        ),
        text=top_corridors['unique_flights'],
        textposition='auto',
        hovertemplate='<b>%{y}</b><br>Flights: %{x}<br>Avg Altitude: %{customdata[0]:,.0f} ft<br>' +
                      'Avg Speed: %{customdata[1]:,.0f} kts<extra></extra>',
        customdata=top_corridors[['avg_altitude_ft', 'avg_speed_kts']].values
    ))
    
    fig.update_layout(
        height=max(400, num_corridors * 20),
        xaxis_title="Number of Unique Flights",
        yaxis_title="",
        template="plotly_white",
        yaxis=dict(autorange="reversed")
    )
    
    st.plotly_chart(fig, use_container_width=True)
    
    # Flights per day analysis
    st.subheader("📅 Busiest Corridors by Daily Traffic")
    
    top_daily = data['corridors'].nlargest(15, 'flights_per_day')
    
    fig_daily = go.Figure()
    
    fig_daily.add_trace(go.Bar(
        y=top_daily['route'],
        x=top_daily['flights_per_day'],
        orientation='h',
        marker=dict(color='#ff7f0e'),
        text=top_daily['flights_per_day'].round(1),
        textposition='auto'
    ))
    
    fig_daily.update_layout(
        height=500,
        xaxis_title="Average Flights per Day",
        yaxis_title="",
        template="plotly_white",
        yaxis=dict(autorange="reversed")
    )
    
    st.plotly_chart(fig_daily, use_container_width=True)
    
    st.markdown("---")
    
    # Egyptian FIR Airspace Heatmap
    st.subheader("🗺️ Egyptian FIR Airspace Utilization Heatmap")
    
    st.write("2D density heatmap showing aircraft position density across Egyptian FIR")
    try:
        st.image("visualisations/egypt_fir_utilisation_heatmap.png", use_container_width=True)
    except:
        st.info("Heatmap visualization not available. Run the notebook to generate images.")
    
    st.markdown("---")
    
    # Airspace Utilization by Altitude Bands
    st.subheader("📊 Airspace Utilization by Altitude Bands")
    
    st.write("Heatmap visualization showing airspace density across different altitude bands")
    try:
        st.image("visualisations/airspace_utilisation_by_altitude_bands.png", use_container_width=True)
    except:
        st.info("Altitude bands visualization not available. Run the notebook to generate images.")

# ==================== AIRLINES & FLEET PAGE ====================
elif page == "Airlines & Fleet":
    st.header("✈️ Airlines & Fleet Analysis")
    
    # Top Aircraft Types
    st.subheader("🛩️ Top Aircraft Types")
    
    if 'flight_records' in data:
        aircraft_counts = data['flight_records']['aircraft_type'].value_counts().head(20)
        
        fig_aircraft_pie = px.pie(
            values=aircraft_counts.values,
            names=aircraft_counts.index,
            color_discrete_sequence=px.colors.qualitative.Set3
        )
        fig_aircraft_pie.update_traces(textposition='inside', textinfo='percent+label')
        fig_aircraft_pie.update_layout(
            height=600,
            template="plotly_white",
            title="Aircraft Type Distribution"
        )
        st.plotly_chart(fig_aircraft_pie, use_container_width=True)
        
        # Fleet intelligence metrics
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Most Common Aircraft", "A320", help="Based on flight count")
        
        with col2:
            wide_body_pct = 26.4
            st.metric("Wide-body Flights", f"{wide_body_pct}%", help="9,911 of 37,533 flights")
        
        with col3:
            narrow_body_pct = 62.8
            st.metric("Narrow-body Flights", f"{narrow_body_pct}%", help="23,583 of 37,533 flights")
    else:
        st.info("Loading aircraft type data...")
    
    st.markdown("---")
    
    # Top airlines metrics
    st.subheader("🏆 Top Airlines by Flight Count")
    
    num_airlines = st.slider("Number of airlines to display:", 5, 30, 10, key="airline_slider")
    
    top_airlines = data['airlines'].head(num_airlines)
    
    fig_airlines_bar = go.Figure()
    
    fig_airlines_bar.add_trace(go.Bar(
        y=top_airlines['airline_name'],
        x=top_airlines['total_flights'],
        orientation='h',
        marker=dict(
            color=top_airlines['total_flights'],
            colorscale='Viridis',
            showscale=True,
            colorbar=dict(title="Flights")
        ),
        text=top_airlines['total_flights'].astype(int),
        textposition='auto',
        hovertemplate='<b>%{y}</b><br>Flights: %{x}<br>Flight Hours: %{customdata[0]:,.0f}<br>' +
                      'Avg Altitude: %{customdata[1]:,.0f} ft<extra></extra>',
        customdata=top_airlines[['total_flight_hours', 'avg_cruise_altitude_ft']].values
    ))
    
    fig_airlines_bar.update_layout(
        height=max(400, num_airlines * 25),
        xaxis_title="Number of Flights",
        yaxis_title="",
        template="plotly_white",
        yaxis=dict(autorange="reversed")
    )
    
    st.plotly_chart(fig_airlines_bar, use_container_width=True)
    
    st.markdown("---")
    
    # Top airlines by flight hours
    st.subheader("⏱️ Top Airlines by Flight Hours")
    
    top_airlines_hours = data['airlines'].nlargest(num_airlines, 'total_flight_hours')
    
    col1, col2 = st.columns(2)
    
    with col1:
        fig_hours = px.bar(
            top_airlines_hours,
            x='airline_name',
            y='total_flight_hours',
            color='total_flight_hours',
            color_continuous_scale='Oranges',
            text=top_airlines_hours['total_flight_hours'].round(0),
            labels={'total_flight_hours': 'Total Flight Hours', 'airline_name': 'Airline'}
        )
        fig_hours.update_traces(textposition='outside')
        fig_hours.update_layout(
            xaxis_tickangle=-45,
            height=400,
            showlegend=False,
            template="plotly_white",
            title="Flight Hours by Airline"
        )
        st.plotly_chart(fig_hours, use_container_width=True)
    
    with col2:
        # Average cruising altitude by airline (top by flights)
        fig_alt = px.bar(
            top_airlines,
            x='airline_name',
            y='avg_cruise_altitude_ft',
            color='avg_cruise_altitude_ft',
            color_continuous_scale='RdYlBu_r',
            text=top_airlines['avg_cruise_altitude_ft'].round(0),
            labels={'avg_cruise_altitude_ft': 'Avg Altitude (ft)', 'airline_name': 'Airline'}
        )
        fig_alt.update_traces(textposition='outside')
        fig_alt.update_layout(
            xaxis_tickangle=-45,
            height=400,
            showlegend=False,
            template="plotly_white",
            title="Average Cruising Altitude"
        )
        st.plotly_chart(fig_alt, use_container_width=True)
    
    st.markdown("---")
    
    # Market share
    st.subheader("📊 Market Share Distribution")
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        # Top 10 + others
        top_10_airlines = data['airlines'].head(10)
        others_flights = data['airlines'][10:]['total_flights'].sum()
        
        market_share = pd.concat([
            top_10_airlines[['airline_name', 'total_flights']],
            pd.DataFrame({'airline_name': ['Others'], 'total_flights': [others_flights]})
        ])
        
        fig_market = px.pie(
            market_share,
            values='total_flights',
            names='airline_name',
            hole=0.4,
            color_discrete_sequence=px.colors.qualitative.Set3
        )
        fig_market.update_traces(textposition='inside', textinfo='percent+label')
        fig_market.update_layout(
            height=450,
            template="plotly_white",
            title="Market Share by Flights"
        )
        st.plotly_chart(fig_market, use_container_width=True)
    
    with col2:
        # By flight hours
        top_10_hours = data['airlines'].nlargest(10, 'total_flight_hours')
        others_hours = data['airlines'].nsmallest(len(data['airlines'])-10, 'total_flight_hours')['total_flight_hours'].sum()
        
        market_share_hours = pd.concat([
            top_10_hours[['airline_name', 'total_flight_hours']],
            pd.DataFrame({'airline_name': ['Others'], 'total_flight_hours': [others_hours]})
        ])
        
        fig_market_hours = px.pie(
            market_share_hours,
            values='total_flight_hours',
            names='airline_name',
            hole=0.4,
            color_discrete_sequence=px.colors.qualitative.Pastel
        )
        fig_market_hours.update_traces(textposition='inside', textinfo='percent+label')
        fig_market_hours.update_layout(
            height=450,
            template="plotly_white",
            title="Market Share by Flight Hours"
        )
        st.plotly_chart(fig_market_hours, use_container_width=True)
    
    st.markdown("---")
    
    # Airlines table
    st.subheader("📋 Complete Airline Statistics")
    
    airline_display = data['airlines'].head(50).copy()
    airline_display = airline_display.rename(columns={
        'airline_name': 'Airline',
        'total_flights': 'Flights',
        'total_flight_hours': 'Flight Hours',
        'avg_cruise_altitude_ft': 'Avg Altitude (ft)'
    })
    airline_display[['Flights', 'Flight Hours', 'Avg Altitude (ft)']] = airline_display[['Flights', 'Flight Hours', 'Avg Altitude (ft)']].round(1)
    
    st.dataframe(airline_display, use_container_width=True, hide_index=True, height=500)

# ==================== CAIRO AIRPORT TRAFFIC PAGE ====================
elif page == "Cairo Airport Traffic":
    st.header("🛫 Cairo Airport (HECA) Traffic Analysis")
    
    # Summary metrics
    st.subheader("📊 Overall Traffic Statistics")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Arrivals", "550", help="Flights arriving at Cairo")
    
    with col2:
        st.metric("Total Departures", "587", help="Flights departing from Cairo")
    
    with col3:
        st.metric("Peak Arrival Hour", "18:00 UTC", help="Busiest hour for arrivals")
    
    with col4:
        st.metric("Peak Departure Hour", "07:00 UTC", help="Busiest hour for departures")
    
    st.markdown("---")
    
    # Wave pattern metrics
    st.subheader("🌊 Arrival & Departure Wave Patterns")
    
    st.info("**Wave Definition:** 3+ flights within a 20-minute window")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### Arrival Waves")
        col_a, col_b = st.columns(2)
        with col_a:
            st.metric("Waves Detected", "447", help="Number of arrival wave events")
        with col_b:
            st.metric("Avg Wave Size", "10.0 flights", help="Average flights per wave")
        
        st.metric("Largest Wave", "35 flights", delta="2025-04-17 18:16 UTC", help="Biggest arrival wave")
        
        # Top 5 largest arrival waves
        st.markdown("**Top 5 Largest Arrival Waves:**")
        arrival_waves_data = {
            'Time': ['2025-04-17 18:16', '2025-04-18 18:16', '2025-04-22 18:16', 
                     '2025-04-23 18:16', '2025-04-21 18:16'],
            'Flights': [35, 29, 29, 29, 27]
        }
        st.dataframe(pd.DataFrame(arrival_waves_data), use_container_width=True, hide_index=True)
    
    with col2:
        st.markdown("### Departure Waves")
        col_a, col_b = st.columns(2)
        with col_a:
            st.metric("Waves Detected", "461", help="Number of departure wave events")
        with col_b:
            st.metric("Avg Wave Size", "10.3 flights", help="Average flights per wave")
        
        st.metric("Largest Wave", "29 flights", delta="2025-04-17 21:16 UTC", help="Biggest departure wave")
        
        # Top 5 largest departure waves
        st.markdown("**Top 5 Largest Departure Waves:**")
        departure_waves_data = {
            'Time': ['2025-04-17 21:16', '2025-04-21 07:16', '2025-04-18 08:16',
                     '2025-04-20 07:16', '2025-04-22 21:16'],
            'Flights': [29, 27, 25, 25, 25]
        }
        st.dataframe(pd.DataFrame(departure_waves_data), use_container_width=True, hide_index=True)
    
    st.markdown("---")
    
    # Cairo airport traffic over time
    st.subheader("📈 Cairo Airport Traffic Over Time")
    
    if 'cairo_arrivals' in data and 'cairo_departures' in data:
        # Group by hour for time series
        cairo_arr = data['cairo_arrivals'].copy()
        cairo_dep = data['cairo_departures'].copy()
        
        cairo_arr['hour'] = pd.to_datetime(cairo_arr['snapshot_time']).dt.floor('H')
        cairo_dep['hour'] = pd.to_datetime(cairo_dep['snapshot_time']).dt.floor('H')
        
        arr_by_hour = cairo_arr.groupby('hour')['hex'].nunique()
        dep_by_hour = cairo_dep.groupby('hour')['hex'].nunique()
        
        fig = go.Figure()
        
        fig.add_trace(go.Scatter(
            x=arr_by_hour.index,
            y=arr_by_hour.values,
            name='Arrivals',
            mode='lines+markers',
            line=dict(color='green', width=2),
            marker=dict(size=4)
        ))
        
        fig.add_trace(go.Scatter(
            x=dep_by_hour.index,
            y=dep_by_hour.values,
            name='Departures',
            mode='lines+markers',
            line=dict(color='blue', width=2),
            marker=dict(size=4)
        ))
        
        fig.update_layout(
            height=450,
            xaxis_title="Date/Time (UTC)",
            yaxis_title="Number of Flights",
            hovermode='x unified',
            template="plotly_white",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Loading Cairo airport traffic data...")
    
    st.markdown("---")
    
    # Average traffic by hour of day
    st.subheader("⏰ Average Cairo Traffic by Hour of Day")
    
    if 'cairo_arrivals' in data and 'cairo_departures' in data:
        cairo_arr['hour_of_day'] = pd.to_datetime(cairo_arr['snapshot_time']).dt.hour
        cairo_dep['hour_of_day'] = pd.to_datetime(cairo_dep['snapshot_time']).dt.hour
        
        avg_arr_by_hour = cairo_arr.groupby('hour_of_day')['hex'].nunique()
        avg_dep_by_hour = cairo_dep.groupby('hour_of_day')['hex'].nunique()
        
        # Reindex to ensure all hours
        all_hours = list(range(24))
        avg_arr_by_hour = avg_arr_by_hour.reindex(all_hours, fill_value=0)
        avg_dep_by_hour = avg_dep_by_hour.reindex(all_hours, fill_value=0)
        
        fig = go.Figure()
        
        fig.add_trace(go.Bar(
            x=all_hours,
            y=avg_arr_by_hour.values,
            name='Arrivals',
            marker=dict(color='green'),
            opacity=0.7
        ))
        
        fig.add_trace(go.Bar(
            x=all_hours,
            y=avg_dep_by_hour.values,
            name='Departures',
            marker=dict(color='blue'),
            opacity=0.7
        ))
        
        fig.update_layout(
            height=450,
            barmode='group',
            xaxis_title="Hour of Day (UTC)",
            yaxis_title="Average Flights per Hour",
            xaxis=dict(dtick=1),
            template="plotly_white",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Loading hourly breakdown...")
    
    st.markdown("---")
    
    # Day of week heatmap
    st.subheader("📅 Traffic Heatmap: Day of Week vs Hour")
    
    if 'cairo_arrivals' in data and 'cairo_departures' in data:
        tab1, tab2 = st.tabs(["Arrivals Heatmap", "Departures Heatmap"])
        
        with tab1:
            cairo_arr['day_of_week'] = pd.to_datetime(cairo_arr['snapshot_time']).dt.day_name()
            
            day_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
            
            arrivals_pivot = cairo_arr.pivot_table(
                values='hex',
                index='hour_of_day',
                columns='day_of_week',
                aggfunc='nunique',
                fill_value=0
            )
            
            # Reorder columns
            arrivals_pivot = arrivals_pivot[[d for d in day_order if d in arrivals_pivot.columns]]
            
            fig_arr_heat = px.imshow(
                arrivals_pivot,
                labels=dict(x="Day of Week", y="Hour of Day (UTC)", color="Flights"),
                x=arrivals_pivot.columns,
                y=arrivals_pivot.index,
                color_continuous_scale="Greens",
                aspect="auto"
            )
            fig_arr_heat.update_layout(height=500, template="plotly_white")
            st.plotly_chart(fig_arr_heat, use_container_width=True)
        
        with tab2:
            cairo_dep['day_of_week'] = pd.to_datetime(cairo_dep['snapshot_time']).dt.day_name()
            
            departures_pivot = cairo_dep.pivot_table(
                values='hex',
                index='hour_of_day',
                columns='day_of_week',
                aggfunc='nunique',
                fill_value=0
            )
            
            # Reorder columns
            departures_pivot = departures_pivot[[d for d in day_order if d in departures_pivot.columns]]
            
            fig_dep_heat = px.imshow(
                departures_pivot,
                labels=dict(x="Day of Week", y="Hour of Day (UTC)", color="Flights"),
                x=departures_pivot.columns,
                y=departures_pivot.index,
                color_continuous_scale="Blues",
                aspect="auto"
            )
            fig_dep_heat.update_layout(height=500, template="plotly_white")
            st.plotly_chart(fig_dep_heat, use_container_width=True)
    else:
        st.info("Loading heatmap data...")
    
    st.markdown("---")
    
    # Summary statistics
    st.subheader("📋 Detailed Statistics")
    
    summary_stats = {
        'Metric': [
            'Total Arrivals',
            'Total Departures',
            'Arrival Waves Detected',
            'Departure Waves Detected',
            'Average Arrival Wave Size',
            'Average Departure Wave Size',
            'Peak Arrival Hour',
            'Peak Departure Hour',
            'Largest Arrival Wave',
            'Largest Departure Wave'
        ],
        'Value': [
            '550 flights',
            '587 flights',
            '447 waves',
            '461 waves',
            '10.0 flights/wave',
            '10.3 flights/wave',
            '18:00 UTC',
            '07:00 UTC',
            '35 flights',
            '29 flights'
        ]
    }
    
    st.dataframe(pd.DataFrame(summary_stats), use_container_width=True, hide_index=True)

# Footer
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #666; padding: 20px;'>
    <p><strong>Egyptian FIR Traffic Analysis Dashboard</strong></p>
    <p>Data Period: April 17-24, 2025 | Analysis includes 500+ snapshots covering 7 days</p>
    <p>Dashboard created with Streamlit & Plotly</p>
</div>
""", unsafe_allow_html=True)
