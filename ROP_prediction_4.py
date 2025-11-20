# upgraded_rop_app.py
import streamlit as st
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime
from io import StringIO

st.set_page_config(page_title="🚀 Innovative Drilling ROP Predictor", layout="wide", initial_sidebar_state="expanded")

# --- Small CSS to make cards and headers nicer ---
st.markdown(
    """
    <style>
    .card { background: linear-gradient(90deg, #ffffff, #f8fbff); padding: 12px; border-radius: 12px; box-shadow: 0 4px 12px rgba(100,100,120,0.08);}
    .small {font-size:0.9rem; color:#555}
    .param-label{font-weight:600}
    </style>
    """, unsafe_allow_html=True
)

# Header
c1_header, c2_header = st.columns([8,2])
with c1_header:
    st.title("🚀 Innovative Drilling ROP Predictor")
    st.markdown("Enter drilling design values, get **live predictions**, engineering feedback, and save results.")
with c2_header:
    st.image("https://img.icons8.com/fluency/48/000000/oil-rig.png", width=56)

# --- Sidebar: presets + sliders ---
st.sidebar.header("Drilling & Reservoir Parameters")
preset = st.sidebar.selectbox("Presets", ["Custom", "Typical PDC Sandstone", "High-WOB Hard-Rock", "Shale Low-ROP"])

presets_map = {
    "Typical PDC Sandstone": dict(wob=120, rpm=100, flow=1400, density=1100, viscosity=45, pp=35, depth=2500, bit="PDC", formation="Sandstone"),
    "High-WOB Hard-Rock": dict(wob=200, rpm=120, flow=1600, density=1150, viscosity=60, pp=40, depth=3500, bit="Diamond", formation="Dolomite"),
    "Shale Low-ROP": dict(wob=80, rpm=60, flow=800, density=1200, viscosity=85, pp=28, depth=2200, bit="Roller Cone", formation="Shale"),
    "Custom": dict(wob=120, rpm=100, flow=1400, density=1100, viscosity=45, pp=35, depth=2500, bit="PDC", formation="Sandstone")
}
p = presets_map[preset]

weight_on_bit = st.sidebar.slider("Weight on Bit (kN)", 50, 400, p["wob"], help="Higher WOB increases ROP up to bit and formation limits.")
rotary_speed = st.sidebar.slider("Rotary Speed (RPM)", 20, 400, p["rpm"], help="Higher RPM increases cutting efficiency but watch vibration.")
pump_flow_rate = st.sidebar.slider("Pump Flow Rate (L/min)", 400, 5000, p["flow"], help="Higher flow improves hole cleaning and bit cooling.")
mud_density = st.sidebar.slider("Drilling Fluid Density (kg/m³)", 900, 2000, p["density"], help="Density affects overbalance and stability.")
mud_viscosity = st.sidebar.slider("Mud Viscosity (cP)", 5, 200, p["viscosity"], help="Viscosity helps carry cuttings; too high impairs hydraulics.")
pore_pressure = st.sidebar.slider("Pore Pressure (MPa)", 5, 150, p["pp"], help="Formation pore pressure (use formation pore pressure estimates).")
depth = st.sidebar.slider("Well Depth (m)", 200, 9000, p["depth"], help="Deeper wells change temperature, stress and tool life.")
bit_type = st.sidebar.selectbox('Bit Type', ['Roller Cone', 'PDC', 'Diamond'], index=['Roller Cone','PDC','Diamond'].index(p["bit"]))
formation_type = st.sidebar.selectbox('Formation Type', ['Sandstone', 'Limestone', 'Shale', 'Dolomite', 'Salt'], index=['Sandstone','Limestone','Shale','Dolomite','Salt'].index(p["formation"]))

st.sidebar.markdown("---")
store_history = st.sidebar.checkbox("Store this run in session history", value=True)
st.sidebar.info("Use presets to quickly test typical designs. Use Custom for detailed tuning.")

# --- Derived factors ---
bit_factor = {'Roller Cone': 1.0, 'PDC': 1.25, 'Diamond': 1.6}
formation_factor = {'Sandstone': 1.3, 'Limestone': 1.0, 'Shale': 0.6, 'Dolomite': 1.1, 'Salt': 1.4}
abrasiveness = {'Sandstone': 1.2, 'Limestone': 1.0, 'Shale': 0.7, 'Dolomite': 1.05, 'Salt': 1.15}
bit_wear = max(0.7, 1.0 - 0.005 * (depth/1000 * abrasiveness[formation_type]))

# --- Original predictor (kept) ---
def predict_rop(wob, rpm, flow, density, viscosity, bit, formation, pp, depth, bit_wear):
    scaling = bit_factor[bit] * formation_factor[formation] * bit_wear
    clean_factor = flow / (viscosity + 20)
    overbalance_local = (density * 9.81 * depth / 1e6) - pp
    overbalance_penalty = max(0.45, 1.0 - (overbalance_local / 52))
    depth_factor = max(0.55, 1.0 - (depth - 1500)/8200)
    rop = (0.042 * wob + 0.107 * rpm + 0.001 * flow) / ((density/1000) + 0.4*viscosity/95) * scaling
    rop *= clean_factor * overbalance_penalty * depth_factor
    return float(np.round(rop, 2)), float(clean_factor), float(depth_factor), float(overbalance_penalty)

# --- UI: Predict button + history ---
col_action_left, col_action_right = st.columns([3,7])
with col_action_left:
    predict_btn = st.button("🔮 Predict ROP", type="primary")
    st.caption("Click to compute predicted ROP with current parameters.")
with col_action_right:
    st.empty()

if "history" not in st.session_state:
    st.session_state.history = []

if predict_btn:
    rop_value, clean_factor, depth_factor, overbalance_penalty = predict_rop(
        weight_on_bit, rotary_speed, pump_flow_rate, mud_density, mud_viscosity,
        bit_type, formation_type, pore_pressure, depth, bit_wear
    )

    # store run
    run = {
        "timestamp": datetime.utcnow().isoformat(),
        "wob": weight_on_bit,
        "rpm": rotary_speed,
        "flow": pump_flow_rate,
        "density": mud_density,
        "viscosity": mud_viscosity,
        "pp": pore_pressure,
        "depth": depth,
        "bit": bit_type,
        "formation": formation_type,
        "bit_wear": round(bit_wear,3),
        "clean_factor": round(clean_factor,3),
        "depth_factor": round(depth_factor,3),
        "overbalance_penalty": round(overbalance_penalty,3),
        "rop_m_per_hr": rop_value
    }
    if store_history:
        st.session_state.history.append(run)

    # --- Results block ---
    st.markdown("### Results & Health")
    card_col1, card_col2, card_col3 = st.columns([3,3,3])
    with card_col1:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.metric(label="Predicted ROP (m/hr)", value=f"{rop_value}", delta=f"{round(rop_value - 50,2)} vs baseline")
        st.progress(min(1.0, rop_value/60))
        st.markdown('</div>', unsafe_allow_html=True)
    with card_col2:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.write(f"**Bit:** {bit_type}  •  **Formation:** {formation_type}")
        st.metric("Bit Wear Factor", f"{bit_wear:.2f}", delta="- replace soon" if bit_wear<0.85 else "healthy")
        st.markdown('</div>', unsafe_allow_html=True)
    with card_col3:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.metric("Cleaning (flow/visc)", f"{clean_factor:.1f}", delta="higher is better")
        st.metric("Overbalance Penalty", f"{overbalance_penalty:.2f}")
        st.markdown('</div>', unsafe_allow_html=True)

    # gauges
    g1, g2, g3 = st.columns(3)
    with g1:
        fig = go.Figure(go.Indicator(mode="gauge+number", value=clean_factor, title={'text': "Cleanliness"}, gauge={'axis': {'range': [0, max(30, clean_factor*1.5)]}}))
        st.plotly_chart(fig, use_container_width=True)
    with g2:
        fig2 = go.Figure(go.Indicator(mode="gauge+number", value=overbalance_penalty, title={'text': "Overbalance Penalty"}, gauge={'axis': {'range': [0.4,1.2]}}))
        st.plotly_chart(fig2, use_container_width=True)
    with g3:
        fig3 = go.Figure(go.Indicator(mode="gauge+number", value=bit_wear, title={'text': "Bit Wear"}, gauge={'axis': {'range': [0.6,1.0]}}))
        st.plotly_chart(fig3, use_container_width=True)

    # feedback
    st.markdown("### Parameter Health & Engineering Feedback")
    warnings = []
    if weight_on_bit < 60: warnings.append("🔵 WOB is low — may not mobilize cutting effectively.")
    if weight_on_bit > 320: warnings.append("🔴 WOB is high — risk to bit or BHA.")
    if rotary_speed < 30: warnings.append("🔵 RPM low — reduces cutting rate.")
    if pump_flow_rate < 800: warnings.append("🔵 Low flow — poor hole cleaning.")
    if mud_viscosity > 120: warnings.append("🔴 Very viscous mud — cleaning may suffer and hydraulic losses increase.")
    if clean_factor < 20: warnings.append("💡 Pump flow / mud viscosity suboptimal; consider raising flow or lowering viscosity.")
    if overbalance_penalty < 0.75: warnings.append("💡 High overbalance — risk of formation damage and lost circulation; reduce mud weight if safe.")
    if depth_factor < 0.75: warnings.append("💡 Depth effects: consider HP/HT tooling, thermally stable fluids, or bit upgrade.")
    if bit_wear < 0.85: warnings.append("💡 Bit wear detected; change bit or select a more robust design.")
    if warnings:
        for w in warnings:
            st.error(w)
    else:
        st.success("All parameters look good — ready to drill!")

    # actionable checklist
    with st.expander("Actionable Checklist & Suggestions"):
        st.write("- If cleaning < 20: increase pump flow by 10–20% and/or reduce viscosity.")
        st.write("- If overbalance penalty < 0.75: evaluate mud weight vs fracture gradient; reduce density cautiously.")
        st.write("- If bit_wear < 0.85: schedule bit change and inspect BHA design.")
        st.write("- Consider PDC for faster ROP in unconsolidated formations; Diamond for abrasive, hard conditions.")

    st.markdown("---")

    # --------------------------
    # New sensitivity plots with flounder/peak behavior
    # --------------------------
    st.subheader("Sensitivity plots (change one parameter, others fixed)")
    st.caption("Red dashed line shows current input value. Black dot marks the peak (flounder point).")

    # define bit-dependent optimums for WOB and RPM to shape curves
    wob_opt_map = {"Roller Cone": 100, "PDC": 140, "Diamond": 180}
    rpm_opt_map = {"Roller Cone": 70,  "PDC": 110, "Diamond": 150}
    wob_opt = wob_opt_map.get(bit_type, 140)
    rpm_opt = rpm_opt_map.get(bit_type, 110)

    # baseline inputs (current)
    base_wob = weight_on_bit
    base_rpm = rotary_speed
    base_flow = pump_flow_rate
    base_density = mud_density
    base_visc = mud_viscosity
    base_pp = pore_pressure
    base_depth = depth

    # helper: a shaped ROP for sensitivity plotting (keeps main dependencies but adds peaks)
    def shaped_rop(wob, rpm, flow, density, viscosity):
        # mechanical base (increasing terms)
        mech = 0.06 * np.sqrt(max(wob,1.0)) + 0.12 * np.log1p(max(rpm,1.0)) + 0.0011 * flow

        # Gaussian-like peak penalties around optimal WOB and RPM
        wob_sigma = 0.30 * wob_opt
        rpm_sigma = 0.30 * rpm_opt
        wob_peak = np.exp(-0.5 * ((wob - wob_opt) / wob_sigma)**2)
        rpm_peak = np.exp(-0.5 * ((rpm - rpm_opt) / rpm_sigma)**2)

        # flow saturation (Michaelis–Menten)
        K_flow = 800.0
        flow_effect = flow / (K_flow + flow)

        # density penalty (higher density reduces ROP gradually)
        density_base = 1100.0
        density_effect = 1.0 - 0.0006 * (density - density_base)  # small linear penalty
        density_effect = np.clip(density_effect, 0.5, 1.2)

        # viscosity effect (too high -> strong penalty)
        visc_scale = 60.0
        visc_effect = np.exp(-viscosity / visc_scale)
        visc_effect = np.clip(visc_effect, 0.2, 1.0)

        # combine, scale and clip
        raw = mech * wob_peak * rpm_peak * flow_effect * density_effect * visc_effect
        # scale to meaningful ROP range
        rop_est = raw * 8.0
        rop_est = np.clip(rop_est, 0.1, 200.0)
        return float(np.round(rop_est, 2))

    # 1) ROP vs WOB (peaked)
    wob_vals = np.linspace(max(50, base_wob*0.4), min(400, base_wob*1.8), 120)
    rop_wob = [shaped_rop(w, base_rpm, base_flow, base_density, base_visc) for w in wob_vals]
    # find peak
    idx_max = int(np.argmax(rop_wob))
    wob_peak_x, wob_peak_y = wob_vals[idx_max], rop_wob[idx_max]
    fig_wob = px.line(x=wob_vals, y=rop_wob, labels={"x":"Weight on Bit (kN)", "y":"ROP (m/hr)"}, title="ROP vs WOB (shows efficient → founder)")
    fig_wob.add_vline(x=base_wob, line=dict(color="red", dash="dash"))
    fig_wob.add_trace(go.Scatter(x=[wob_peak_x], y=[wob_peak_y], mode="markers+text", text=["flounder"], textposition="top center", marker=dict(color="black", size=8)))
    st.plotly_chart(fig_wob, use_container_width=True)

    # 2) ROP vs RPM (peaked / flounder)
    rpm_vals = np.linspace(max(20, base_rpm*0.3), min(400, base_rpm*2.0), 120)
    rop_rpm = [shaped_rop(base_wob, r, base_flow, base_density, base_visc) for r in rpm_vals]
    idx_max = int(np.argmax(rop_rpm))
    rpm_peak_x, rpm_peak_y = rpm_vals[idx_max], rop_rpm[idx_max]
    fig_rpm = px.line(x=rpm_vals, y=rop_rpm, labels={"x":"Rotary Speed (RPM)", "y":"ROP (m/hr)"}, title="ROP vs RPM (shows flounder point)")
    fig_rpm.add_vline(x=base_rpm, line=dict(color="red", dash="dash"))
    fig_rpm.add_trace(go.Scatter(x=[rpm_peak_x], y=[rpm_peak_y], mode="markers+text", text=["flounder"], textposition="top center", marker=dict(color="black", size=8)))
    st.plotly_chart(fig_rpm, use_container_width=True)

    # 3) ROP vs Flow (saturating)
    flow_vals = np.linspace(max(200, base_flow*0.2), min(6000, base_flow*2.0), 120)
    rop_flow = [shaped_rop(base_wob, base_rpm, f, base_density, base_visc) for f in flow_vals]
    idx_max = int(np.argmax(rop_flow))
    flow_peak_x, flow_peak_y = flow_vals[idx_max], rop_flow[idx_max]
    fig_flow = px.line(x=flow_vals, y=rop_flow, labels={"x":"Pump Flow Rate (L/min)", "y":"ROP (m/hr)"}, title="ROP vs Flow Rate (saturating cleaning effect)")
    fig_flow.add_vline(x=base_flow, line=dict(color="red", dash="dash"))
    # annotate saturation plateau (optional)
    st.plotly_chart(fig_flow, use_container_width=True)

    # 4) ROP vs Density (slow decreasing)
    density_vals = np.linspace(max(900, base_density*0.6), min(2000, base_density*1.4), 120)
    rop_density = [shaped_rop(base_wob, base_rpm, base_flow, d, base_visc) for d in density_vals]
    idx_max = int(np.argmax(rop_density))
    den_peak_x, den_peak_y = density_vals[idx_max], rop_density[idx_max]
    fig_density = px.line(x=density_vals, y=rop_density, labels={"x":"Mud Density (kg/m³)", "y":"ROP (m/hr)"}, title="ROP vs Mud Density (higher density → lower ROP)")
    fig_density.add_vline(x=base_density, line=dict(color="red", dash="dash"))
    st.plotly_chart(fig_density, use_container_width=True)

    # 5) ROP vs Viscosity (too high viscosity reduces ROP)
    visc_vals = np.linspace(max(5, base_visc*0.2), min(200, base_visc*2.0), 120)
    rop_visc = [shaped_rop(base_wob, base_rpm, base_flow, base_density, v) for v in visc_vals]
    idx_max = int(np.argmax(rop_visc))
    visc_peak_x, visc_peak_y = visc_vals[idx_max], rop_visc[idx_max]
    fig_visc = px.line(x=visc_vals, y=rop_visc, labels={"x":"Mud Viscosity (cP)", "y":"ROP (m/hr)"}, title="ROP vs Mud Viscosity (too viscous → lower ROP)")
    fig_visc.add_vline(x=base_visc, line=dict(color="red", dash="dash"))
    st.plotly_chart(fig_visc, use_container_width=True)

# --- History / table + CSV export ---
if st.session_state.history:
    st.markdown("### Run History")
    df_hist = pd.DataFrame(st.session_state.history)
    st.dataframe(df_hist.sort_values("timestamp", ascending=False).reset_index(drop=True).head(10))
    csv_buf = df_hist.to_csv(index=False)
    st.download_button("⬇️ Download History CSV", data=csv_buf, file_name="rop_history.csv", mime="text/csv")
else:
    st.info("No runs saved in session history yet. Enable 'Store this run' in sidebar to collect results.")
