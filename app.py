
import streamlit as st
import math

st.set_page_config(page_title="Two-way simply supported slab (beta)", layout="wide")

st.title("Two-way simply supported slab — IS 456 (beta)")
st.markdown("This app implements a simplified design flow for two-way slabs (simply supported on four sides) following IS 456:2000 logic and the Moment Coefficient Method (Annex D). **Results use conservative approximations and interpolation of code tables.**")

with st.form("inputs"):
    st.subheader("Geometry & materials")
    Lx = st.number_input("Short span Lx (m)", value=4.5, format="%.3f")
    Ly = st.number_input("Long span Ly (m)", value=6.3, format="%.3f")
    live = st.number_input("Characteristic live load (kN/m²)", value=10.0, format="%.3f")
    floor_finish = st.number_input("Floor finish (kN/m²)", value=1.0, format="%.3f")
    fck = st.selectbox("Concrete grade fck (N/mm²)", options=[25,30,35,40,45], index=0)
    fy = st.selectbox("Steel grade fy (N/mm²)", options=[250,415,500], index=1)
    cover = st.number_input("Nominal cover (mm)", value=20)
    bar_dia = st.selectbox("Assumed main bar diameter (mm)", options=[8,10,12,16], index=2)
    submit = st.form_submit_button("Run design")

if not submit:
    st.info("Enter inputs and press *Run design*")
    st.stop()

# --- Helper tables (interpolated values drawn from IS 456 Table D-2.1 / Table 27 - condensed) ---
alpha_table = {
    1.0: (0.062, 0.062),
    1.1: (0.074, 0.061),
    1.2: (0.084, 0.059),
    1.3: (0.093, 0.055),
    1.4: (0.099, 0.051),
    1.5: (0.104, 0.046),
    1.75:(0.113, 0.037),
    2.0: (0.118, 0.029),
    2.5: (0.122, 0.020),
    3.0: (0.124, 0.014),
}

def interp_alpha(ratio):
    keys = sorted(alpha_table.keys())
    if ratio <= keys[0]:
        return alpha_table[keys[0]]
    if ratio >= keys[-1]:
        return alpha_table[keys[-1]]
    for i in range(len(keys)-1):
        a=keys[i]; b=keys[i+1]
        if a <= ratio <= b:
            ax, ay = alpha_table[a]; bx, by = alpha_table[b]
            t = (ratio - a)/(b-a)
            return (ax + t*(bx-ax), ay + t*(by-ay))
    return alpha_table[keys[0]]

# basic conversions and assumptions
Lx_eff = Lx + 0.18  # approximate: clear span + effective depth estimate (m)
Ly_eff = Ly + 0.18
basic_ratio = 35.0
if max(Lx, Ly) > 3.5 or live > 3.0:
    basic_ratio = 25.0
d_prov = (min(Lx, Ly)*1000.0) / basic_ratio  # in mm (use shorter span for thickness guidance)
clear_cover = cover - 5 if cover > 5 else cover  # allowance (IS note)
bar_d = bar_dia
D_overall = math.ceil((d_prov + bar_d + clear_cover)/10.0)*10  # round mm to 10mm

# Loads
density_concrete = 25.0  # kN/m3
dead_unit = (D_overall/1000.0) * density_concrete  # self weight per m2 (kN/m2)
w_total = dead_unit + floor_finish + live
w_design = 1.5 * w_total  # factor

# Moment coefficients
ratio = round(Ly_eff / Lx_eff, 3)
alpha_x, alpha_y = interp_alpha(ratio)
Mx = alpha_x * w_design * (Lx_eff**2)  # kN-m per meter width
My = alpha_y * w_design * (Lx_eff**2)
Mmax = max(Mx, My)

# Depth check simplified (as per tutorial)
b = 1000.0  # mm
d_req = math.sqrt((Mmax*1e6) / (0.138 * b * fck))
d_req = math.ceil(d_req)  # mm
d_final = max(d_prov, d_req)
D_final = math.ceil((d_final + bar_d + clear_cover)/10.0)*10

# Reinforcement using sample interpolation
def interp_Pt(mu):
    pts = [(0.5, 0.18), (0.91, 0.264), (1.5, 0.449), (2.0, 0.60)]
    if mu <= pts[0][0]:
        return pts[0][1]
    if mu >= pts[-1][0]:
        return pts[-1][1]
    for i in range(len(pts)-1):
        a,pa = pts[i]; b,pb = pts[i+1]
        if a <= mu <= b:
            t = (mu - a)/(b-a)
            return pa + t*(pb-pa)
    return pts[-1][1]

mu = (Mmax*1e6) / (b * (d_final**2))
Pt = interp_Pt(mu)
Ast_req = Pt * b * d_final / 100.0  # mm2 per m

area_bar = math.pi*(bar_d**2)/4.0  # mm2
spacing = math.floor(1000.0 * area_bar / Ast_req)  # mm
if spacing < 100:
    spacing = 100

Vux = w_design * Lx_eff / 2.0  # kN (per meter)
Vuy = w_design * Ly_eff / 2.0
tau_cx = (Vux*1000.0) / (b * d_final)
tau_cy = (Vuy*1000.0) / (b * d_final)
tau_allow = 0.4 if fck<=30 else 0.45
shear_ok = (tau_cx < tau_allow) and (tau_cy < tau_allow)

st.subheader("Design summary (step-by-step)")
st.markdown("**Inputs:**\n\n- Lx = {:.3f} m, Ly = {:.3f} m\n- Live load = {:.3f} kN/m², Floor finish = {:.3f} kN/m²\n- fck = {} N/mm², fy = {} N/mm²\n- Nominal cover = {} mm, assumed bar dia = {} mm\n\n**Assumptions / notes:**\n- IS 456:2000 Annex D (Moment coefficient method) coefficients used (interpolated).\n- Conservative span-to-effective-depth ratio chosen = {} (user-adjusted logic per tutorial)\n- Some code tables (Pt vs M/(bd²), shear strength table) used by interpolation/approximation.\n".format(Lx, Ly, live, floor_finish, fck, fy, cover, bar_d, basic_ratio))

st.markdown("### Step A — Provisional depth")
st.write("Provisional effective depth (d) based on span/depth = {} -> d_prov = {:.0f} mm".format(basic_ratio, d_prov))
st.write("Overall thickness (rounded) D ≈ {} mm".format(D_final))

st.markdown("### Step B — Moment coefficients and design moments")
st.write("Effective spans (approx): l_x,eff = {:.3f} m, l_y,eff = {:.3f} m".format(Lx_eff, Ly_eff))
st.write("ly/lx = {} → αx = {:.5f}, αy = {:.5f} (interpolated from IS Table D-2.1).".format(ratio, alpha_x, alpha_y))
st.write("Factored uniformly distributed load w = {:.3f} kN/m²".format(w_design))
st.write("Design moments: Mx = {:.3f} kN·m/m, My = {:.3f} kN·m/m — Governing M = {:.3f} kN·m/m".format(Mx, My, Mmax))

st.markdown("### Step C — Depth check (IS-based simplified expression)")
st.write("Required d (from Mu_lim expression) = {:.0f} mm → adopted d = {:.0f} mm".format(d_req, d_final))

st.markdown("### Step D — Reinforcement (approx)")
st.write("M/(b d^2) = {:.3f} → Pt (percent) ≈ {:.3f}% (interpolated from sample points)".format(mu, Pt*100))
st.write("Required steel area per m width A_st = {:.1f} mm²/m".format(Ast_req))
st.write("For Ø{} mm bars (area = {:.1f} mm²), spacing ≈ {} mm (center-to-center).".format(bar_d, area_bar, spacing))

st.markdown("### Step E — Shear check (approx)")
st.write("Vu_x = {:.2f} kN → τ_cx = {:.3f} N/mm²".format(Vux, tau_cx))
st.write("Vu_y = {:.2f} kN → τ_cy = {:.3f} N/mm²".format(Vuy, tau_cy))
st.write("Conservative allowable τ ≈ {:.2f} N/mm² → shear OK: {}".format(tau_allow, shear_ok))

st.markdown("### Remarks and next steps")
st.write("- This tool provides **preliminary** design values using IS 456 tables and conservative approximations.")
st.write("- For final design: use full IS table lookups (Pt table, shear table), check minimum reinforcement, bar curtailment, development lengths and detailing clauses, and deflection/crack checks using IS clauses or more detailed procedures.")

st.success("Design run complete — treat results as preliminary and implement full code checks in final design.")
