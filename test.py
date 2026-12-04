import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns 


df = pd.read_csv("data/RELI.csv")

#print(df.info()) #display the infromation about the dataset
#print(df.describe()) # dispaly the statistical summary of the dataset
#print(df.isnull().sum()) #check the missing values in the dataset

df  = df.rename(columns={"Price":"Close", "Vol.":"Volume"})
print(df.columns.tolist())

df["Date"] = pd.to_datetime(df["Date"], format="%d-%m-%Y") #convert the Date column to datetime format
df = df.sort_values("Date") #Sort the dateset by the date 
df = df.set_index("Date") #set the Date column as the index of the dataset
plt.plot(df.index, df["Close"])
#print(df.head()) # display the  first 5 rows of the dataset

price_columns = ["Close", "Open", "High", "Low"]

for col in price_columns:
    df[col] = pd.to_numeric(
        df[col].astype(str).str.replace(",", "", regex=False),
        errors="coerce"
    )
d
#print(df.index.min())
#print(df.index.max())
#print(len(df))
#print(df[["Close","SMA_20", "SMA_50"]].tail(10)) #display the last 10 rows of the dataset for the columns close, sma20 and sma50

#convert the Volume column to numeric type
def convert_volume(value):
    value = str(value).strip().upper() #convert the value to string and remove any leading/trailing whitespace and convert it to uppercase 

    if value.endswith("M"):
        return float(value[:-1]) * 1_000_000  #if the value ends with M remove the m and mulitply by 1 million  

    elif value.endswith("K"):
        return float(value[:-1]) * 1_000 #if the value ends with K remove the K and multiply by 1 thousand 

    elif value.endswith("B"):
        return float(value[:-1]) * 1_000_000_000 # if the value ends with the B remove the B and muiltiply by 1 billion

    return pd.to_numeric(value, errors="coerce") #if the value does not end with m, k or b convert it to  numeric type using pd.tonumeric() function and return the result


def calculate_rsi(data, period=14):
    delta = data.diff() #calculate the difference between the current and previous closing price 
    gain = delta.clip(lower=0) #calculate the gain by clipping the negative values to 0
    loss = -delta.clip(upper=0) #calculate the loss by clipping the positive values

    avg_gain = gain.pd.Series(np.nan, index=data.index)#create a new series with the same index as the data and fil it with nan 
    avg_loss = loss.pd.Series(np.nan, index=data.index)

    avg_gain.iloc

df["SMA_20"] = df["Close"].rolling(window=20).mean() #calculate the 20 day simple moving average. 
df["SMA_50"] = df["Close"].rolling(window=50).mean() #calculate the 50 day simple moving average. 

#graph for the stock price of the RELI 
plt.figure(figsize=(16,7)) 
plt.plot(
    df.index,
    df["Close"],
    label="Closing Price",
    color="blue",
    linewidth=1.8
) 

plt.plot(
    df.index,
    df["SMA_20"],
    label="20-day SMA",
    color="orange",
    linewidth=1.8
)

plt.plot(
    df.index,
    df["SMA_50"],
    label="50-day SMA",
    color="green",
    linewidth=1.8
)
plt.title("Reliance Industries  Stock Analysis", fontsize=16)

minimum = df["Low"].min()
maximum = df["High"].max()

plt.ylim(minimum - 50, maximum + 50)

plt.yticks(
    np.arange(
        np.floor((minimum - 50) / 50) * 50,
        np.ceil((maximum + 50)/50)  * 50 +1 ,
        50
    )
)

plt.xlabel("Date")
plt.ylabel("Price (INR)")

plt.legend() #disaply the legend of the graph
plt.grid(alpha=0.3 ) #display the grid of the graph with alpha value of 0.3


plt.tight_layout()
plt.show()

