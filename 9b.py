# streamlit_anonymizer_dp.py
import streamlit as st
import pandas as pd
import numpy as np

# ------------------------- Dummy Dataset -------------------------
data = {
    'Name': ['Alice', 'Bob', 'Charlie', 'David', 'Eve', 'Frank', 'Grace', 'Heidi'],
    'Age': [25, 29, 28, 42, 45, 41, 55, 52],
    'Zipcode': ['10001', '10001', '10002', '10003', '10003', '10002', '10004', '10004'],
    'Condition': ['Flu', 'Cold', 'Flu', 'Diabetes', 'Hypertension', 'Diabetes', 'Arthritis', 'Arthritis'],
    'Disease': ['None', 'None', 'None', 'COVID-19', 'Heart-Attack', 'COVID-19', 'Flu', 'Flu']
}
df = pd.DataFrame(data)

# ------------------------- Utility Functions -------------------------
def evaluate_k_anonymity(df, qis):
    return df.groupby(qis).size() if qis else pd.Series(dtype=int)

def evaluate_l_diversity(df, qis, sa):
    return df.groupby(qis)[sa].nunique()

def evaluate_t_closeness(df, qis, sa):
    overall_dist = df[sa].value_counts(normalize=True)
    closeness = {}
    for name, group in df.groupby(qis):
        group_dist = group[sa].value_counts(normalize=True)
        emd = 0
        for val in overall_dist.index:
            emd += abs(overall_dist.get(val, 0) - group_dist.get(val, 0))
        closeness[name] = emd / 2
    return pd.Series(closeness)

# ------------------------- Generalization -------------------------
def generalize_age(age):
    if age <= 30: return "20-30"
    elif age <= 50: return "40-50"
    else: return "50-60"

def generalize_zip(zipcode):
    return str(zipcode)[:3] + "**"

def generalize_condition(condition):
    infections = {"Flu", "Cold", "COVID-19"}
    chronic = {"Diabetes", "Hypertension", "Arthritis", "Heart-Attack"}
    if condition in infections: return "Infection"
    if condition in chronic: return "Chronic"
    return "Other"

def apply_generalization(df, qis):
    df_gen = df.copy()
    for col in qis:
        if col.lower() == "age":
            df_gen[col] = df_gen[col].apply(generalize_age)
        elif col.lower() == "zipcode":
            df_gen[col] = df_gen[col].apply(generalize_zip)
        elif col.lower() == "condition":
            df_gen[col] = df_gen[col].apply(generalize_condition)
        else:
            df_gen[col] = df_gen[col].astype(str)
    return df_gen

# ------------------------- Differential Privacy -------------------------
def apply_dp_numeric(series, epsilon):
    """Add Laplace noise to numeric column."""
    sensitivity = series.max() - series.min()
    scale = sensitivity / epsilon if epsilon > 0 else 0
    noise = np.random.laplace(0, scale, size=len(series))
    return series + noise

def apply_dp_categorical(series, epsilon):
    """Randomly perturb categorical values based on ε."""
    categories = series.unique()
    n = len(categories)
    p = np.exp(epsilon) / (np.exp(epsilon) + n - 1) if epsilon > 0 else 1.0 / n
    noisy_series = []
    for val in series:
        if np.random.rand() < p:
            noisy_series.append(val)
        else:
            noisy_series.append(np.random.choice([c for c in categories if c != val]))
    return pd.Series(noisy_series, index=series.index)

def apply_dp(df, numeric_cols, categorical_cols, epsilon):
    df_dp = df.copy()
    for col in numeric_cols:
        df_dp[col] = apply_dp_numeric(df_dp[col], epsilon)
    for col in categorical_cols:
        df_dp[col] = apply_dp_categorical(df_dp[col], epsilon)
    return df_dp

# ------------------------- Streamlit App -------------------------
st.title("Healthcare Data Anonymizer with Differential Privacy (Dummy Data)")

st.subheader("Original Dataset")
st.dataframe(df)

# Settings
identifiers = ['Name']
quasi_identifiers = ['Age', 'Zipcode', 'Condition']
sensitive_attributes = ['Disease']

k_value = st.number_input("Set k (k-Anonymity)", min_value=1, value=2, step=1)
l_value = st.number_input("Set l (l-Diversity)", min_value=1, value=2, step=1)
t_threshold = st.slider("Set t-Closeness threshold (max)", 0.0, 1.0, 0.2, 0.01)
epsilon = st.number_input("Set ε (Differential Privacy)", min_value=0.01, value=1.0, step=0.01)

if st.button("Anonymize & Apply DP"):
    # Remove identifiers
    df_anon = df.drop(columns=identifiers)

    # Generalization for QIs
    df_generalized = apply_generalization(df_anon, quasi_identifiers)

    # k-Anonymity suppression
    group_sizes = evaluate_k_anonymity(df_generalized, quasi_identifiers)
    to_keep = df_generalized.merge(group_sizes.rename('group_size'), left_on=quasi_identifiers, right_index=True)
    df_anonymized = to_keep[to_keep['group_size'] >= k_value].drop(columns='group_size')

    # Differential Privacy
    numeric_cols = [c for c in quasi_identifiers if df_anonymized[c].dtype in [int, float]]
    categorical_cols = [c for c in quasi_identifiers if df_anonymized[c].dtype == object]
    df_final = apply_dp(df_anonymized, numeric_cols, categorical_cols, epsilon)

    st.subheader("Anonymized Dataset with DP")
    st.dataframe(df_final)

    # Privacy Metrics
    st.subheader("Privacy Metrics")
    k_sizes = evaluate_k_anonymity(df_final, quasi_identifiers)
    st.write("k-Anonymity:")
    st.write(k_sizes)
    st.write(f"Minimum k-value: {k_sizes.min()}")

    l_sizes = evaluate_l_diversity(df_final, quasi_identifiers, sensitive_attributes[0])
    st.write("l-Diversity:")
    st.write(l_sizes)
    st.write(f"Minimum l-value: {l_sizes.min()}")

    t_values = evaluate_t_closeness(df_final, quasi_identifiers, sensitive_attributes[0])
    st.write("t-Closeness:")
    st.write(t_values)
    st.write(f"Max t-closeness: {t_values.max():.3f}")
    if t_values.max() <= t_threshold:
        st.success("t-Closeness satisfied")
    else:
        st.warning("t-Closeness NOT satisfied")
