import pandas as pd
import logging
from pathlib import Path

logger = logging.getLogger("ECO-AIMS.HEI.DataLoader")

def load_historical_energy_data(config, days=365):
    """
    Load historical energy data (demand, GHI, temperature) from CSV files.
    
    Args:
        config: EcoAimsConfig object containing paths.
        days: Number of past days to load (default 365).
        
    Returns:
        pd.DataFrame: Combined DataFrame with datetime index.
    """
    try:
        data_dir = config.energy_data_dir
        logger.info(f"Loading data from {data_dir}")
        
        # Get filenames from config
        demand_file = getattr(config, 'demand_file', 'D_2006_2024.csv')
        supply_file = getattr(config, 'supply_file', 'S_2006_2024.csv')
        
        demand_path = data_dir / demand_file
        supply_path = data_dir / supply_file
        
        if not demand_path.exists() or not supply_path.exists():
            logger.error(f"Data files not found: {demand_path} or {supply_path}")
            # Fallback for testing/validation if files missing
            return pd.DataFrame(columns=['demand', 'ghi', 't_outdoor', 'wind_speed'])

        # Load Data
        df_d = pd.read_csv(demand_path)
        df_s = pd.read_csv(supply_path)
        
        # Helper to parse datetime
        def parse_datetime(df):
            return pd.to_datetime(df[['YEAR', 'MO', 'DY', 'HR']].rename(columns={
                'YEAR': 'year', 'MO': 'month', 'DY': 'day', 'HR': 'hour'
            }))
            
        df_d['datetime'] = parse_datetime(df_d)
        df_d.set_index('datetime', inplace=True)
        
        df_s['datetime'] = parse_datetime(df_s)
        df_s.set_index('datetime', inplace=True)
        
        # Extract required columns
        # Demand
        data_d = df_d[['kWh_per_jam']].rename(columns={'kWh_per_jam': 'demand'})
        
        # Supply (GHI and Temp)
        # ALLSKY_SFC_SW_DWN is typically GHI in NASA POWER data
        # T2M is Temperature at 2m
        # WS10M is Wind Speed at 10m
        data_s = df_s[['ALLSKY_SFC_SW_DWN', 'T2M', 'WS10M']].rename(columns={
            'ALLSKY_SFC_SW_DWN': 'ghi',
            'T2M': 't_outdoor',
            'WS10M': 'wind_speed'
        })
        
        # Merge
        full_df = pd.merge(data_d, data_s, left_index=True, right_index=True, how='inner')
        
        # Sort index
        full_df.sort_index(inplace=True)
        
        # Resample to ensure hourly continuity
        full_df = full_df.resample('h').mean()
        
        # Fill missing values
        full_df = full_df.interpolate(method='time').bfill().ffill()
        
        # Filter by days
        if days:
            start_date = full_df.index.max() - pd.Timedelta(days=days)
            full_df = full_df[full_df.index >= start_date]
            
        logger.info(f"Loaded {len(full_df)} rows of historical data from {demand_file} and {supply_file}.")
        return full_df
        
    except Exception as e:
        logger.error(f"Error loading historical data: {e}")
        return pd.DataFrame(columns=['demand', 'ghi', 't_outdoor', 'wind_speed'])
