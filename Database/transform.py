# Intended to define a class for transformations
import pandas as pd


if __name__ == "__main__":
    bus_df = pd.read_json("Data/bus_data_20250509_134531.json")
    print(bus_df.head())
