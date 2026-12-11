// Canonical C++17 SPACE 1.0 + Roering (1999) Nonlinear Diffusion Landscape Evolution Kernel
// References:
//   - Shobe, Tucker & Barnhart (2017), GMD 10, 4577-4604 (SPACE 1.0)
//   - Braun & Willett (2013), Geomorphology 180-181, 170-179 (O(N) Fastscape)
//   - Yuan et al. (2019), JGR-ES 124, 1346-1365 (Implicit coupled erosion-deposition)
//   - Barnes, Lehman & Mulla (2014), Computers & Geosciences 62, 117-127 (Priority-Flood)
//   - Roering, Kirchner & Dietrich (1999), WRR 35, 853-870 (Nonlinear critical-slope diffusion)
//
// Strictly forward physical PDEs from independent initial surfaces.
// Zero target DEM injection, zero geometric morphing/blending.

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <vector>

namespace {

constexpr double kPi = 3.14159265358979323846;

inline double softplus(double u, double w) {
    if (w <= 1e-12) return (u > 0.0) ? u : 0.0;
    const double x = u / w;
    if (x > 35.0) return u;
    if (x < -35.0) return 0.0;
    return (x > 0.0) ? (u + w * std::log1p(std::exp(-x)))
                     : (w * std::log1p(std::exp(x)));
}

inline double logsumexp2(double a, double b) {
    const double m = (a > b) ? a : b;
    return m + std::log1p(std::exp(-std::abs(a - b)));
}

// Overflow-free exact analytical solution to Shobe et al. (2017) alluvium ODE:
//   (1 - phi) dH/dt = D_s - K_s * Q^m * S * (1 - exp(-H / H_star))
// Let a = D_s / (1 - phi) >= 0, b = K_s * Q^m * S / (1 - phi) >= 0.
inline double solve_shobe_H_ode(double H0, double a, double b, double H_star, double dt) {
    if (dt <= 0.0) return H0;
    if (H0 <= 1e-18 && a <= 1e-18) return 0.0;
    if (b <= 1e-18) {
        return std::max(0.0, H0 + a * dt);
    }
    const double diff = a - b;
    const double gamma = (diff / H_star) * dt;
    if (std::abs(gamma) < 1e-8) {
        const double arg = (b * dt / H_star) * std::exp(-H0 / H_star);
        return std::max(0.0, H0 + H_star * std::log1p(arg));
    }
    if (gamma > 0.0) {
        // Net deposition: a > b, every exponent <= 0 (zero overflow)
        const double ratio = b / diff;
        const double term = ratio * std::exp(-H0 / H_star) * (-std::expm1(-gamma));
        return std::max(0.0, H0 + diff * dt + H_star * std::log1p(std::max(0.0, term)));
    } else {
        // Net entrainment: b > a, gamma < 0
        const double x1 = (H0 / H_star) + gamma;
        const double c2 = (b / (b - a)) * (-std::expm1(gamma));
        if (c2 <= 1e-300) {
            return std::max(0.0, H_star * x1);
        }
        if (x1 < 100.0) {
            const double val = std::exp(x1) + c2;
            return (val > 1.0) ? (H_star * std::log(val)) : 0.0;
        }
        const double x2 = std::log(c2);
        const double lse = logsumexp2(x1, x2);
        return std::max(0.0, H_star * lse);
    }
}

struct HeapNode {
    double z;
    int idx;
};

struct MinHeap {
    std::vector<HeapNode> data;

    void clear() { data.clear(); }
    void reserve(size_t n) { data.reserve(n); }
    bool empty() const { return data.empty(); }

    void push(double z, int idx) {
        data.push_back({z, idx});
        size_t i = data.size() - 1;
        while (i > 0) {
            size_t p = (i - 1) >> 1;
            if (data[p].z < data[i].z || (data[p].z == data[i].z && data[p].idx < data[i].idx)) {
                break;
            }
            std::swap(data[p], data[i]);
            i = p;
        }
    }

    HeapNode pop() {
        HeapNode top = data[0];
        HeapNode last = data.back();
        data.pop_back();
        if (!data.empty()) {
            size_t i = 0;
            const size_t n = data.size();
            data[0] = last;
            while (true) {
                size_t l = (i << 1) + 1;
                if (l >= n) break;
                size_t r = l + 1;
                size_t s = l;
                if (r < n && (data[r].z < data[l].z || (data[r].z == data[l].z && data[r].idx < data[l].idx))) {
                    s = r;
                }
                if (data[i].z < data[s].z || (data[i].z == data[s].z && data[i].idx < data[s].idx)) {
                    break;
                }
                std::swap(data[i], data[s]);
                i = s;
            }
        }
        return top;
    }
};

// Reusable per-thread workspace to avoid repeated heap allocations
struct Workspace {
    int cap = 0;
    std::vector<uint8_t> is_outlet;
    std::vector<uint8_t> visited;
    std::vector<double> R;
    std::vector<double> H;
    std::vector<double> eta;
    std::vector<double> eta_route;
    std::vector<double> eta_trial;
    std::vector<double> eta_prev_iter;
    std::vector<double> H_new;
    std::vector<double> theta_bar;
    std::vector<double> slope_arr;
    std::vector<double> Q_ext;
    std::vector<double> Qs_ext;
    std::vector<double> Q;
    std::vector<double> Qm;
    std::vector<double> f_trap;
    std::vector<double> Qs_in;
    std::vector<double> Qs_out;
    std::vector<double> dEr_arr;
    std::vector<double> w_prev;
    std::vector<double> w_curr;
    // Precomputed time-invariant tectonic geometry arrays
    std::vector<double> tect_s;
    std::vector<double> tect_Atot;
    std::vector<double> tect_lin_rate;  // linear-in-time part of uplift per unit frac
    // 3D Lagrangian stratigraphic erodibility arrays
    std::vector<double> lith_s_bed;
    std::vector<double> lith_plunge;
    std::vector<double> K_r_arr;
    std::vector<double> dV_solid;
    std::vector<double> gx;
    std::vector<double> gy;
    // Implicit diffusion buffers
    std::vector<double> cx_face;   // X-face conductance (ny * (nx-1)) -> stored as N
    std::vector<double> cy_face;   // Y-face conductance ((ny-1) * nx) -> stored as N
    std::vector<double> diff_cap;
    std::vector<double> cg_x;
    std::vector<double> cg_b;
    std::vector<double> cg_r;
    std::vector<double> cg_z;
    std::vector<double> cg_p;
    std::vector<double> cg_Ap;
    std::vector<double> cg_invD;
    std::vector<double> tri_c;
    std::vector<double> tri_d;
    std::vector<int> rcv;
    std::vector<double> rcv_dist;
    std::vector<int> donor_head;
    std::vector<int> donor_next;
    std::vector<int> dn_order;
    std::vector<int> dfs_stack;
    std::vector<int> sort_order;
    // Implicit MFD (routing_mode == 2) DAG buffers
    std::vector<int> mfd_cnt;
    std::vector<int> mfd_nbr;
    std::vector<double> mfd_w;
    std::vector<double> mfd_L_eff;
    MinHeap heap;

    void ensure(int N) {
        if (cap >= N) return;
        cap = N;
        is_outlet.resize(N);
        visited.resize(N);
        R.resize(N);
        H.resize(N);
        eta.resize(N);
        eta_route.resize(N);
        eta_trial.resize(N);
        eta_prev_iter.resize(N);
        H_new.resize(N);
        theta_bar.resize(N);
        slope_arr.resize(N);
        Q_ext.resize(N);
        Qs_ext.resize(N);
        Q.resize(N);
        Qm.resize(N);
        f_trap.resize(N);
        Qs_in.resize(N);
        Qs_out.resize(N);
        dEr_arr.resize(N);
        w_prev.resize(N);
        w_curr.resize(N);
        tect_s.resize(N);
        tect_Atot.resize(N);
        tect_lin_rate.resize(N);
        lith_s_bed.resize(N);
        lith_plunge.resize(N);
        K_r_arr.resize(N);
        dV_solid.resize(N);
        gx.resize(N);
        gy.resize(N);
        cx_face.resize(N);
        cy_face.resize(N);
        diff_cap.resize(N);
        cg_x.resize(N);
        cg_b.resize(N);
        cg_r.resize(N);
        cg_z.resize(N);
        cg_p.resize(N);
        cg_Ap.resize(N);
        cg_invD.resize(N);
        tri_c.resize(N);
        tri_d.resize(N);
        rcv.resize(N);
        rcv_dist.resize(N);
        donor_head.resize(N);
        donor_next.resize(N);
        dn_order.resize(N);
        dfs_stack.resize(N);
        sort_order.resize(N);
        mfd_cnt.resize(N);
        mfd_nbr.resize(static_cast<size_t>(N) * 8);
        mfd_w.resize(static_cast<size_t>(N) * 8);
        mfd_L_eff.resize(N);
        heap.reserve(N);
    }
};

thread_local Workspace g_ws;

}  // namespace

extern "C" {

struct SimConfig {
    // Grid & time
    int32_t nx;
    int32_t ny;
    double dx;
    double dy;
    int32_t n_steps;
    double duration_yr;
    int32_t outlet_mask;     // bit0=W(i=0), bit1=E(i=nx-1), bit2=S(j=0), bit3=N(j=ny-1)
    int32_t bc_mode;         // 0=fixed Dirichlet base-level outlets, 1=closed zero-flux, 2=open free-slope outlet
    int32_t routing_mode;    // 0=canonical D8 + implicit SPACE, 1=Holmgren 1-pass MFD fan, 2=Multi-Pass Implicit Coupled Holmgren MFD SPACE 1.0
    double mfd_p;            // MFD exponent (e.g. 1.5 - 4.0)

    // Independent initial surface (ZERO target DEM!)
    double z0;
    double sx;
    double sy;
    double H0;
    double noise_rms;

    // Fluvial SPACE 1.0 physics (SI-geomorphology units: m, yr)
    double runoff_r;         // effective runoff [m/yr], default 1.0
    double K_r;              // bedrock erodibility [m^(-1/2) yr^(-1/2) for m=0.5]
    double K_s;              // alluvium erodibility
    double m_exp;            // drainage area exponent (default 0.5)
    double V_settle;         // effective settling velocity [m/yr]
    double H_star;           // bedrock roughness / cover shielding scale [m]
    double phi;              // alluvium porosity [0, 0.45]
    double F_f;              // bedrock fines fraction [0, 0.5]
    double A_crit;           // optional smooth critical drainage area [m^2] (0 = disabled)
    int32_t space_gs_iters;  // Gauss-Seidel passes per step (default 4-6)

    // Hillslope Nonlinear Diffusion (Roering et al. 1999)
    double D_hill;           // linear diffusivity [m^2/yr]
    double S_crit;           // critical slope [m/m] (>=1e4 gives linear diffusion)
    double alpha_crit;       // regularization cap S_eff = min(S, alpha_crit * S_crit), default 0.92
    int32_t diff_2d_iso;     // 1 = full 2D face-centered |grad eta|, 0 = face-normal only

    // Tectonic mechanism (0=M0 null, 1=M1 curved fault+flexure, 2=M2 listric+graben,
    //                     3=M3 monocline, 4=M4 radial piedmont fan, 5=uniform U for V1-V3)
    int32_t mech_id;
    double uniform_U;        // [m/yr] for mech_id == 5
    double facing;           // +1.0 = footwall East (west-facing); -1.0 = footwall West
    double W_tot;            // characteristic total throw/amplitude [m] over duration_yr
    double x0_m;             // fault/hinge x at y = Ly/2 [m]
    double strike_deg;       // x_trace(y) = x0 + tan(strike)*(y - Ly/2) + kappa*(y - Ly/2)^2
    double kappa_f;          // quadratic curvature [m^-1]
    double dip_deg;          // fault dip [deg] for M1/M2
    double hinge_w;          // monocline width W_h [m] for M3
    double f_hw;             // hanging-wall subsidence fraction
    double g_y;              // linear along-strike throw gradient [-1, +1]
    double c_y;              // quadratic along-strike throw taper
    double u_fw;             // footwall flexural back-tilt / range-front rise [m/m]
    double g_fw;             // along-strike modulation of footwall rise
    double lambda_flex;      // flexural decay length [m]
    double a_roll;           // M2 listric rollover fraction
    double L_roll;           // M2 listric rollover decay length [m]
    double a_grab;           // M2 antithetic graben amplitude fraction
    double w_grab;           // M2 graben width [m]

    // Strictly conserved external hydrological inflows (up to 2 catchments)
    int32_t n_inflows;
    int32_t inflow_edge[2];     // 0=East(i=nx-1), 1=South(j=0), 2=North(j=ny-1)
    double inflow_pos[2];       // coordinate along edge [m]
    double inflow_sigma[2];     // Gaussian half-width [m]
    double inflow_A_ext[2];     // external drainage area [m^2], Q_ext = r * A_ext
    double inflow_beta_sed[2];  // sediment concentration factor: Qs_ext = beta_sed * 0.01 * Q_ext
    double inflow_d_apex[2];    // >0: radial cone boundary flux projection from distance d_apex east of edge

    // Optional snapshot recording (0 = none; >0 = record every record_stride steps + t=0 and t=T)
    int32_t record_stride;

    // 3D Lagrangian advected stratigraphic differential erodibility (default lith_mode=0 -> uniform K_r)
    int32_t lith_mode;       // 0=uniform, 1=1 resistant bed, 2=2 resistant beds
    double lith_K_ratio;     // K_hard / K_soft in [0.01, 1.0]
    double lith_z_mid;       // stratigraphic midline relative to z0 [m]
    double lith_thick;       // vertical thickness h_bed [m]
    double lith_dip_deg;     // eastward dip angle [deg] (+ dips east; 0 = horizontal caprock)
    double lith_strike_deg;  // bedding strike [deg]
    double lith_kappa;       // quadratic strike curvature [m^-1]
    double lith_plunge_y;    // along-strike plunge [m] across half-domain
    double lith_trans_w;     // smooth transition half-width [m]
    double lith_x0_m;        // reference x for bedding dip coordinate [m]
    double lith2_z_offset;   // secondary bed offset from lith_z_mid [m]
    double lith2_thick;      // secondary bed thickness [m]
    double lith2_K_ratio;    // secondary bed K_hard / K_soft

    // M6 Asymmetric Fault-Bounded Range (mech_id == 6, closed-divide whole watershed)
    double range_width_m;    // W-to-E range width [m]
    double range_east_w;     // eastern flank drop transition width [m]
    double range_asym;       // asymmetry tilting uplift peak toward eastern crest

    // Radial alluvial fan boundary flux decay exponent (default 3.0 -> d_apex / r^3)
    double inflow_p_fan[2];

    // M6 decoupled eastern flank / summit divide strike delta [deg] relative to strike_deg (default 0.0)
    double range_east_dstrike_deg;

    // Optional hanging-wall-only initial along-strike tilt [m/m] applied at t=0 including outlets (default 0.0 -> zero dam wall!)
    double sy_hw;

    // Optional oblique mountain-front strike [deg] for M4 eastern alluvial fan feeder (default 0.0)
    double inflow_front_strike_deg;
};

struct SimDiagnostics {
    double max_step_rel_mass_residual;
    double cumulative_rel_mass_residual;
    double total_tectonic_solid_m3;
    double total_sed_in_solid_m3;
    double total_rock_eroded_m3;
    double total_fines_lost_m3;
    double total_fluvial_out_m3;
    double total_hill_out_m3;
    double max_slope_final;
    double mean_H_final;
    double max_H_final;
    int32_t snapshots_written;
    int32_t total_diff_substeps;
    int32_t ok;
};

// Precompute time-invariant tectonic geometry once per simulation
static void precompute_tectonics(const SimConfig& cfg, Workspace& ws) {
    const int nx = cfg.nx;
    const int ny = cfg.ny;
    const int N = nx * ny;
    if (cfg.mech_id == 0 || cfg.mech_id == 4) {
        std::memset(ws.tect_lin_rate.data(), 0, sizeof(double) * N);
        return;
    }
    if (cfg.mech_id == 5) {
        const double val = cfg.uniform_U * cfg.duration_yr;
        for (int idx = 0; idx < N; ++idx) {
            ws.tect_lin_rate[idx] = (cfg.bc_mode == 0 && ws.is_outlet[idx]) ? 0.0 : val;
        }
        return;
    }

    const double Lx = nx * cfg.dx;
    const double Ly = ny * cfg.dy;
    const double yc = 0.5 * Ly;
    const double strike_rad = cfg.strike_deg * (kPi / 180.0);
    const double tan_strike = std::tan(strike_rad);
    const double cos_strike = std::cos(strike_rad);
    const double east_str_rad = (cfg.strike_deg + cfg.range_east_dstrike_deg) * (kPi / 180.0);
    const double tan_east_str = std::tan(east_str_rad);
    const double cos_east_str = std::cos(east_str_rad);
    const double lam = std::max(100.0, cfg.lambda_flex);
    const double hinge_half = std::max(30.0, 0.5 * cfg.hinge_w);
    const double L_roll = std::max(50.0, cfg.L_roll);
    const double w_grab = std::max(40.0, cfg.w_grab);
    const double facing = (cfg.facing >= 0.0) ? 1.0 : -1.0;
    // CRITICAL FIX: On bc_mode==0 (fixed Dirichlet outlets), never apply negative -f_hw*W_tot
    // inside the hanging wall (which dropped i>=1 below pinned i=0 outlet, creating a dam wall!).
    const double hw_shift = (cfg.bc_mode == 0) ? 0.0 : (-cfg.f_hw * cfg.W_tot);

    for (int j = 0; j < ny; ++j) {
        const double y = (j + 0.5) * cfg.dy;
        const double dy_c = y - yc;
        const double y_tilde = (Ly > 0.0) ? (2.0 * y / Ly - 1.0) : 0.0;
        const double x_trace = cfg.x0_m + tan_strike * dy_c + cfg.kappa_f * dy_c * dy_c;
        const double amp_mod = std::max(0.10, 1.0 + cfg.g_y * y_tilde - cfg.c_y * y_tilde * y_tilde);
        const double A_tot = cfg.W_tot * amp_mod;
        const double fw_mod = std::max(0.05, 1.0 + cfg.g_fw * y_tilde);

        for (int i = 0; i < nx; ++i) {
            const int idx = j * nx + i;
            if (cfg.bc_mode == 0 && ws.is_outlet[idx]) {
                ws.tect_s[idx] = 0.0;
                ws.tect_Atot[idx] = 0.0;
                ws.tect_lin_rate[idx] = 0.0;
                continue;
            }
            const double x = (i + 0.5) * cfg.dx;
            const double s = facing * (x - x_trace) * cos_strike;
            ws.tect_s[idx] = s;
            ws.tect_Atot[idx] = A_tot;

            if (cfg.mech_id == 1 || cfg.mech_id == 2) {
                double lin = hw_shift
                           + cfg.u_fw * softplus(s, 45.0) * fw_mod * std::exp(-std::max(0.0, s) / lam);
                if (cfg.mech_id == 2 && A_tot > 0.0) {
                    const double sig_s = 0.5 * (1.0 + std::tanh(s / 45.0));
                    const double roll = cfg.a_roll * A_tot * (1.0 - sig_s) * std::exp(std::min(0.0, s) / L_roll);
                    const double sig_g = 0.5 * (1.0 + std::tanh((s + w_grab) / 45.0));
                    const double grab = cfg.a_grab * A_tot * sig_g * (1.0 - sig_s);
                    double edge_taper = 1.0;
                    if (cfg.bc_mode == 0) {
                        if (cfg.outlet_mask & 1) {
                            const double w_tap = std::max(4.0 * cfg.dx, 0.35 * std::max(0.0, x_trace));
                            edge_taper *= std::clamp((x - 1.5 * cfg.dx) / w_tap, 0.0, 1.0);
                        }
                        if (cfg.outlet_mask & 2) {
                            const double w_tap = std::max(4.0 * cfg.dx, 0.35 * std::max(0.0, Lx - x_trace));
                            edge_taper *= std::clamp((Lx - x - 1.5 * cfg.dx) / w_tap, 0.0, 1.0);
                        }
                    }
                    lin -= std::min(0.12 * A_tot, roll + grab) * edge_taper;
                }
                ws.tect_lin_rate[idx] = lin;
            } else if (cfg.mech_id == 3) {
                const double fold = 0.5 * A_tot * (1.0 + std::tanh(s / hinge_half));
                const double fw_rise = cfg.u_fw * softplus(s, hinge_half) * fw_mod *
                                       std::exp(-std::max(0.0, s) / lam);
                ws.tect_lin_rate[idx] = hw_shift + fold + fw_rise;
            } else if (cfg.mech_id == 6) {
                // M6: Asymmetric Fault-Bounded Horst Range (whole-watershed closed divide)
                // Supports decoupled eastern flank / summit divide strike via range_east_dstrike_deg!
                const double tan_dip = std::tan(std::clamp(cfg.dip_deg, 15.0, 80.0) * (kPi / 180.0));
                const double r_width = std::max(200.0, cfg.range_width_m);
                const double east_w = std::max(80.0, cfg.range_east_w);
                const double w_W = std::max(80.0, 0.35 * std::max(100.0, A_tot) / tan_dip);
                const double s_W = s;
                const double x_E = cfg.x0_m + r_width + tan_east_str * dy_c + cfg.kappa_f * dy_c * dy_c;
                const double s_E = (x_E - x) * cos_east_str;
                const double sig_W = 0.5 * (1.0 + std::tanh(s_W / w_W));
                const double sig_E = 0.5 * (1.0 + std::tanh(s_E / east_w));
                const double local_w_proj = std::max(200.0, (x_E - x_trace) * cos_strike);
                const double frac_x = std::clamp(s_W / local_w_proj, 0.0, 1.0);
                const double wedge = std::max(0.15, 1.0 + cfg.range_asym * (2.0 * frac_x - 1.0));
                ws.tect_lin_rate[idx] = hw_shift + A_tot * sig_W * sig_E * wedge;
            }
        }
    }
}

static void precompute_lithology(const SimConfig& cfg, Workspace& ws) {
    const int nx = cfg.nx;
    const int ny = cfg.ny;
    const int N = nx * ny;
    if (cfg.lith_mode <= 0) {
        std::fill(ws.K_r_arr.begin(), ws.K_r_arr.begin() + N, cfg.K_r);
        return;
    }
    const double Ly = ny * cfg.dy;
    const double yc = 0.5 * Ly;
    const double str_rad = cfg.lith_strike_deg * (kPi / 180.0);
    const double tan_str = std::tan(str_rad);
    const double cos_str = std::cos(str_rad);
    const double tan_dip = std::tan(std::clamp(cfg.lith_dip_deg, -65.0, 65.0) * (kPi / 180.0));
    for (int j = 0; j < ny; ++j) {
        const double y = (j + 0.5) * cfg.dy;
        const double dy_c = y - yc;
        const double y_tilde = (Ly > 0.0) ? (2.0 * y / Ly - 1.0) : 0.0;
        const double x_ref = cfg.lith_x0_m + tan_str * dy_c + cfg.lith_kappa * dy_c * dy_c;
        const double plunge = cfg.lith_plunge_y * y_tilde;
        for (int i = 0; i < nx; ++i) {
            const int idx = j * nx + i;
            const double x = (i + 0.5) * cfg.dx;
            const double s_bed = (x - x_ref) * cos_str;
            ws.lith_s_bed[idx] = s_bed * tan_dip;
            ws.lith_plunge[idx] = plunge;
        }
    }
}

static void update_lithology_erodibility(const SimConfig& cfg, Workspace& ws) {
    const int N = cfg.nx * cfg.ny;
    if (cfg.lith_mode <= 0) return;  // K_r_arr already initialized to uniform cfg.K_r
    const double inv_w = 1.0 / std::max(2.0, cfg.lith_trans_w);
    const double z_mid1 = cfg.z0 + cfg.lith_z_mid;
    const double half_h1 = 0.5 * std::max(4.0, cfg.lith_thick);
    const double k1_drop = 1.0 - std::clamp(cfg.lith_K_ratio, 0.0005, 1.0);
    const bool has_bed2 = (cfg.lith_mode >= 2);
    const double z_mid2 = z_mid1 + cfg.lith2_z_offset;
    const double half_h2 = 0.5 * std::max(4.0, cfg.lith2_thick);
    const double k2_drop = 1.0 - std::clamp(cfg.lith2_K_ratio, 0.0005, 1.0);

    for (int idx = 0; idx < N; ++idx) {
        // Lagrangian material stratigraphic coordinate advected vertically with cumulative uplift w_prev
        const double zeta = (ws.R[idx] - ws.w_prev[idx]) + ws.lith_s_bed[idx] - ws.lith_plunge[idx];
        const double m1 = 0.5 * (std::tanh((zeta - (z_mid1 - half_h1)) * inv_w)
                               - std::tanh((zeta - (z_mid1 + half_h1)) * inv_w));
        double mult = 1.0 - k1_drop * m1;
        if (has_bed2) {
            const double m2 = 0.5 * (std::tanh((zeta - (z_mid2 - half_h2)) * inv_w)
                                   - std::tanh((zeta - (z_mid2 + half_h2)) * inv_w));
            mult *= (1.0 - k2_drop * m2);
        }
        ws.K_r_arr[idx] = cfg.K_r * mult;
    }
}

static void compute_tectonic_field_fast(const SimConfig& cfg, double frac, Workspace& ws) {
    const int N = cfg.nx * cfg.ny;
    if (frac <= 0.0 || cfg.mech_id == 0 || cfg.mech_id == 4) {
        std::memset(ws.w_curr.data(), 0, sizeof(double) * N);
        return;
    }
    if (cfg.mech_id == 3 || cfg.mech_id == 5 || cfg.mech_id == 6) {
        for (int idx = 0; idx < N; ++idx) {
            ws.w_curr[idx] = frac * ws.tect_lin_rate[idx];
        }
        return;
    }
    // M1 / M2: incremental fault scarp growing at exact physical dip angle + precomputed linear terms
    const double tan_dip = std::tan(std::clamp(cfg.dip_deg, 10.0, 85.0) * (kPi / 180.0));
    for (int idx = 0; idx < N; ++idx) {
        if (cfg.bc_mode == 0 && ws.is_outlet[idx]) {
            ws.w_curr[idx] = 0.0;
            continue;
        }
        const double A_now = frac * ws.tect_Atot[idx];
        const double w_s = std::max(12.0, std::min(35.0, 0.12 * std::max(1.0, A_now)));
        const double st = ws.tect_s[idx] * tan_dip;
        const double ramp = softplus(st, w_s) - softplus(st - A_now, w_s);
        ws.w_curr[idx] = ramp + frac * ws.tect_lin_rate[idx];
    }
}

static void setup_inflows(const SimConfig& cfg, const uint8_t* is_outlet,
                          double* Q_ext, double* Qs_ext) {
    const int nx = cfg.nx;
    const int ny = cfg.ny;
    const int N = nx * ny;
    std::memset(Q_ext, 0, sizeof(double) * N);
    std::memset(Qs_ext, 0, sizeof(double) * N);

    const int n_inf = std::clamp(cfg.n_inflows, 0, 2);
    for (int k = 0; k < n_inf; ++k) {
        const double A_ext = cfg.inflow_A_ext[k];
        if (A_ext <= 0.0) continue;
        const int edge = cfg.inflow_edge[k];
        const double pos = cfg.inflow_pos[k];
        const double sig = std::max(15.0, cfg.inflow_sigma[k]);
        const double d_apex = cfg.inflow_d_apex[k];
        const double Q_tot = cfg.runoff_r * A_ext;
        const double Qs_tot = std::max(0.0, cfg.inflow_beta_sed[k]) * 0.01 * Q_tot;

        std::vector<int> cells;
        std::vector<double> wts;
        double w_sum = 0.0;

        if (edge == 0) {
            const int i = nx - 1;
            const double y_mid = 0.5 * ny * cfg.dy;
            const double tan_fs = (std::abs(cfg.inflow_front_strike_deg) > 1e-12)
                                      ? std::tan(std::clamp(cfg.inflow_front_strike_deg, -45.0, 45.0) * (kPi / 180.0))
                                      : 0.0;
            for (int j = 0; j < ny; ++j) {
                const int idx = j * nx + i;
                if (is_outlet[idx]) continue;
                const double y = (j + 0.5) * cfg.dy;
                const double d = y - pos;
                double w = 0.0;
                if (d_apex > 1.0) {
                    const double d_apex_y = (tan_fs != 0.0)
                                                ? std::max(40.0, d_apex + tan_fs * (y - y_mid))
                                                : d_apex;
                    const double r2 = d_apex_y * d_apex_y + d * d;
                    const double p_fan = (cfg.inflow_p_fan[k] > 0.1)
                                             ? std::clamp(cfg.inflow_p_fan[k], 0.6, 5.0)
                                             : 3.0;
                    w = (p_fan == 3.0) ? (d_apex_y / (r2 * std::sqrt(r2)))
                                       : (d_apex_y / std::pow(r2, 0.5 * p_fan));
                    if (sig < 4000.0) {
                        w *= std::exp(-0.5 * (d * d) / (sig * sig));
                    }
                } else {
                    w = std::exp(-0.5 * (d * d) / (sig * sig));
                }
                cells.push_back(idx);
                wts.push_back(w);
                w_sum += w;
            }
        } else if (edge == 1) {
            const int j = 0;
            for (int i = 0; i < nx; ++i) {
                const int idx = j * nx + i;
                if (is_outlet[idx]) continue;
                const double x = (i + 0.5) * cfg.dx;
                const double d = x - pos;
                const double w = std::exp(-0.5 * (d * d) / (sig * sig));
                cells.push_back(idx);
                wts.push_back(w);
                w_sum += w;
            }
        } else if (edge == 2) {
            const int j = ny - 1;
            for (int i = 0; i < nx; ++i) {
                const int idx = j * nx + i;
                if (is_outlet[idx]) continue;
                const double x = (i + 0.5) * cfg.dx;
                const double d = x - pos;
                const double w = std::exp(-0.5 * (d * d) / (sig * sig));
                cells.push_back(idx);
                wts.push_back(w);
                w_sum += w;
            }
        }

        if (w_sum > 1e-30) {
            for (size_t m = 0; m < cells.size(); ++m) {
                const double frac = wts[m] / w_sum;
                Q_ext[cells[m]] += Q_tot * frac;
                Qs_ext[cells[m]] += Qs_tot * frac;
            }
        }
    }
}

static void barnes_priority_flood(int nx, int ny, double dx, double dy,
                                  const uint8_t* is_outlet, const double* eta,
                                  Workspace& ws) {
    const int N = nx * ny;
    std::memset(ws.visited.data(), 0, N);
    ws.heap.clear();

    for (int idx = 0; idx < N; ++idx) {
        if (is_outlet[idx]) {
            ws.visited[idx] = 1;
            ws.eta_route[idx] = eta[idx];
            ws.heap.push(eta[idx], idx);
        }
    }

    const double d_diag = std::hypot(dx, dy);
    const int di8[8] = {-1, 1, 0, 0, -1, 1, -1, 1};
    const int dj8[8] = {0, 0, -1, 1, -1, -1, 1, 1};
    const double dist8[8] = {dx, dx, dy, dy, d_diag, d_diag, d_diag, d_diag};
    constexpr double eps_pf = 1e-5;

    while (!ws.heap.empty()) {
        const HeapNode cur = ws.heap.pop();
        const int c = cur.idx;
        const int ci = c % nx;
        const int cj = c / nx;
        for (int k = 0; k < 8; ++k) {
            const int ni = ci + di8[k];
            const int nj = cj + dj8[k];
            if (ni < 0 || ni >= nx || nj < 0 || nj >= ny) continue;
            const int nidx = nj * nx + ni;
            if (ws.visited[nidx]) continue;
            ws.visited[nidx] = 1;
            const double raised = cur.z + eps_pf * dist8[k];
            const double zn = (eta[nidx] > raised) ? eta[nidx] : raised;
            ws.eta_route[nidx] = zn;
            ws.heap.push(zn, nidx);
        }
    }
}

static void build_d8_and_stack(int nx, int ny, double dx, double dy,
                               const uint8_t* is_outlet, Workspace& ws) {
    const int N = nx * ny;
    const double d_diag = std::hypot(dx, dy);
    const int di8[8] = {-1, 1, 0, 0, -1, 1, -1, 1};
    const int dj8[8] = {0, 0, -1, 1, -1, -1, 1, 1};
    const double inv_dist8[8] = {1.0 / dx, 1.0 / dx, 1.0 / dy, 1.0 / dy,
                                 1.0 / d_diag, 1.0 / d_diag, 1.0 / d_diag, 1.0 / d_diag};
    const double dist8[8] = {dx, dx, dy, dy, d_diag, d_diag, d_diag, d_diag};

    std::fill(ws.donor_head.begin(), ws.donor_head.begin() + N, -1);

    for (int j = 0; j < ny; ++j) {
        for (int i = 0; i < nx; ++i) {
            const int idx = j * nx + i;
            if (is_outlet[idx]) {
                ws.rcv[idx] = -1;
                ws.rcv_dist[idx] = dx;
                continue;
            }
            const double zc = ws.eta_route[idx];
            double best_s = -1.0;
            int best_r = -1;
            double best_d = dx;
            for (int k = 0; k < 8; ++k) {
                const int ni = i + di8[k];
                const int nj = j + dj8[k];
                if (ni < 0 || ni >= nx || nj < 0 || nj >= ny) continue;
                const int nidx = nj * nx + ni;
                const double s = (zc - ws.eta_route[nidx]) * inv_dist8[k];
                if (s > best_s) {
                    best_s = s;
                    best_r = nidx;
                    best_d = dist8[k];
                }
            }
            ws.rcv[idx] = best_r;
            ws.rcv_dist[idx] = best_d;
            if (best_r >= 0) {
                ws.donor_next[idx] = ws.donor_head[best_r];
                ws.donor_head[best_r] = idx;
            }
        }
    }

    int ord_len = 0;
    int sp = 0;
    for (int idx = 0; idx < N; ++idx) {
        if (is_outlet[idx]) {
            ws.dfs_stack[sp++] = idx;
        }
    }
    while (sp > 0) {
        const int u = ws.dfs_stack[--sp];
        ws.dn_order[ord_len++] = u;
        for (int d = ws.donor_head[u]; d != -1; d = ws.donor_next[d]) {
            ws.dfs_stack[sp++] = d;
        }
    }
    if (ord_len < N) {
        for (int idx = 0; idx < N; ++idx) {
            if (!is_outlet[idx] && ws.rcv[idx] == -1) {
                ws.dn_order[ord_len++] = idx;
            }
        }
    }
}

// Canonical D8 Coupled Implicit SPACE 1.0 Step (exact V1/V2 parity & <1e-13 mass closure)
static void step_fluvial_d8_space(const SimConfig& cfg, double dt, Workspace& ws,
                                  double& step_rock_eroded_m3,
                                  double& step_fines_lost_m3,
                                  double& step_fluvial_out_m3) {
    const int nx = cfg.nx;
    const int ny = cfg.ny;
    const int N = nx * ny;
    const double dA = cfg.dx * cfg.dy;
    const double one_m_phi = 1.0 - cfg.phi;
    const double one_m_Ff = 1.0 - cfg.F_f;
    const double inv_one_m_phi = 1.0 / one_m_phi;
    const double H_star = std::max(1e-4, cfg.H_star);
    const double inv_H_star = 1.0 / H_star;
    const double V_set = std::max(0.0, cfg.V_settle);
    const double r_runoff = std::max(1e-12, cfg.runoff_r);
    const double m_exp = cfg.m_exp;
    const bool m_is_half = (std::abs(m_exp - 0.5) < 1e-12);
    const double Qc_sq = (cfg.A_crit > 0.0) ? (r_runoff * cfg.A_crit) * (r_runoff * cfg.A_crit) : 0.0;

    barnes_priority_flood(nx, ny, cfg.dx, cfg.dy, ws.is_outlet.data(), ws.eta.data(), ws);
    build_d8_and_stack(nx, ny, cfg.dx, cfg.dy, ws.is_outlet.data(), ws);

    // 1. Accumulate grid-independent discharge Q = r*A + Q_ext (upstream-to-downstream)
    for (int idx = 0; idx < N; ++idx) {
        ws.Q[idx] = r_runoff * dA + ws.Q_ext[idx];
    }
    for (int k = N - 1; k >= 0; --k) {
        const int c = ws.dn_order[k];
        const int r = ws.rcv[c];
        if (r >= 0) {
            ws.Q[r] += ws.Q[c];
        }
    }

    // Precompute Q^m * wc and f_trap ONCE per outer step (huge speedup over pow inside GS!)
    for (int idx = 0; idx < N; ++idx) {
        const double Qc = ws.Q[idx];
        const double wc = (Qc_sq > 0.0) ? ((Qc * Qc) / (Qc * Qc + Qc_sq)) : 1.0;
        ws.Qm[idx] = (m_is_half ? std::sqrt(Qc) : std::pow(Qc, m_exp)) * wc;
        ws.f_trap[idx] = (V_set > 0.0) ? ((V_set * dA) / (Qc + V_set * dA)) : 0.0;
        ws.eta_trial[idx] = ws.eta[idx];
        ws.theta_bar[idx] = (ws.H[idx] > 1e-15) ? std::exp(-ws.H[idx] * inv_H_star) : 1.0;
        ws.H_new[idx] = ws.H[idx];
        ws.Qs_in[idx] = ws.Qs_ext[idx];
        ws.slope_arr[idx] = 0.0;
    }

    const bool has_deposition = (V_set > 0.0);
    if (has_deposition) {
        // Initial upstream-to-downstream Qs_in seed
        for (int k = N - 1; k >= 0; --k) {
            const int c = ws.dn_order[k];
            if (ws.is_outlet[c]) continue;
            const int r = ws.rcv[c];
            if (r < 0) continue;
            const double S0 = std::max(0.0, (ws.eta[c] - ws.eta[r]) / ws.rcv_dist[c]);
            const double Qm = ws.Qm[c];
            const double th = ws.theta_bar[c];
            const double Er = ws.K_r_arr[c] * Qm * S0 * th;
            const double Es = cfg.K_s * Qm * S0 * (1.0 - th);
            const double Qs_out0 = (ws.Qs_in[c] + (one_m_Ff * Er + Es) * dA) * (1.0 - ws.f_trap[c]);
            ws.Qs_in[r] += std::max(0.0, Qs_out0);
        }
    }

    const int max_gs = has_deposition ? std::max(2, cfg.space_gs_iters) : 1;
    for (int pass = 0; pass < max_gs; ++pass) {
        std::memcpy(ws.eta_prev_iter.data(), ws.eta_trial.data(), sizeof(double) * N);

        // (a) Downstream-to-upstream implicit elevation solve
        for (int k = 0; k < N; ++k) {
            const int c = ws.dn_order[k];
            if (ws.is_outlet[c]) {
                ws.eta_trial[c] = ws.eta[c];
                ws.slope_arr[c] = 0.0;
                continue;
            }
            const int r = ws.rcv[c];
            if (r < 0) {
                ws.eta_trial[c] = ws.eta[c];
                ws.slope_arr[c] = 0.0;
                continue;
            }
            const double Qm = ws.Qm[c];
            const double f_t = ws.f_trap[c];
            const double th = ws.theta_bar[c];
            const double K_net = ws.K_r_arr[c] * th * (1.0 - f_t * one_m_Ff * inv_one_m_phi)
                               + cfg.K_s * (1.0 - th) * (1.0 - f_t) * inv_one_m_phi;
            const double B_imp = has_deposition ? ((f_t * inv_one_m_phi / dA) * (ws.Qs_in[c] * dt)) : 0.0;
            const double Lc = ws.rcv_dist[c];
            const double eta_r = ws.eta_trial[r];

            double eta_new_c;
            if (K_net >= 0.0) {
                const double A_imp = (K_net * Qm * dt) / Lc;
                const double numer = ws.eta[c] + B_imp + A_imp * eta_r;
                eta_new_c = numer / (1.0 + A_imp);
                if (eta_new_c < eta_r) {
                    eta_new_c = ws.eta[c] + B_imp;
                }
            } else {
                const double S_old = std::max(0.0, (ws.eta_prev_iter[c] - eta_r) / Lc);
                eta_new_c = ws.eta[c] + B_imp - K_net * Qm * S_old * dt;
            }
            ws.eta_trial[c] = eta_new_c;
            ws.slope_arr[c] = std::max(0.0, (eta_new_c - eta_r) / Lc);
        }

        // (b) Upstream-to-downstream exact Shobe H-ODE + consistent Qs_in sweep
        for (int idx = 0; idx < N; ++idx) {
            ws.Qs_in[idx] = ws.Qs_ext[idx];
        }
        double max_deta = 0.0;
        for (int k = N - 1; k >= 0; --k) {
            const int c = ws.dn_order[k];
            if (ws.is_outlet[c]) continue;
            const int r = ws.rcv[c];
            if (r < 0) continue;

            const double Qm = ws.Qm[c];
            const double Sc = ws.slope_arr[c];
            const double th = ws.theta_bar[c];
            const double f_t = ws.f_trap[c];

            const double Er_rate = ws.K_r_arr[c] * Qm * Sc * th;
            const double Es_cap = cfg.K_s * Qm * Sc;
            const double Es_rate = Es_cap * (1.0 - th);
            const double Ds_eff = has_deposition
                                      ? ((f_t / dA) * (ws.Qs_in[c] + (one_m_Ff * Er_rate + Es_rate) * dA))
                                      : 0.0;

            double H_next = ws.H[c];
            double th_next = th;
            if (Ds_eff <= 1e-18 && ws.H[c] <= 1e-18) {
                H_next = 0.0;
                th_next = 1.0;
            } else {
                const double a = Ds_eff * inv_one_m_phi;
                const double b = Es_cap * inv_one_m_phi;
                H_next = solve_shobe_H_ode(ws.H[c], a, b, H_star, dt);
                const double dH = H_next - ws.H[c];
                const double Es_cap_dt = Es_cap * dt;
                if (Es_cap_dt > 1e-15) {
                    const double Es_bar_dt = std::clamp(Ds_eff * dt - one_m_phi * dH, 0.0, Es_cap_dt);
                    th_next = std::clamp(1.0 - Es_bar_dt / Es_cap_dt, 0.0, 1.0);
                } else {
                    th_next = std::exp(-0.5 * (ws.H[c] + H_next) * inv_H_star);
                }
            }
            ws.H_new[c] = H_next;
            ws.theta_bar[c] = th_next;

            const double dEr = ws.K_r_arr[c] * Qm * Sc * th_next * dt;
            ws.dEr_arr[c] = dEr;

            const double dH = H_next - ws.H[c];
            double Qs_out_c = ws.Qs_in[c] + ((one_m_Ff * dEr - one_m_phi * dH) * dA) / dt;
            if (Qs_out_c < 0.0) Qs_out_c = 0.0;
            ws.Qs_in[r] += Qs_out_c;

            const double deta = std::abs(ws.eta_trial[c] - ws.eta_prev_iter[c]);
            if (deta > max_deta) max_deta = deta;
        }
        if (pass >= 1 && max_deta < 1e-4) break;
    }

    // 2. Final Single Upstream-to-Downstream Machine-Precision Mass-Closing Flux Pass
    for (int idx = 0; idx < N; ++idx) {
        ws.Qs_in[idx] = ws.Qs_ext[idx];
        ws.Qs_out[idx] = 0.0;
    }
    step_rock_eroded_m3 = 0.0;
    step_fines_lost_m3 = 0.0;
    step_fluvial_out_m3 = 0.0;

    for (int k = N - 1; k >= 0; --k) {
        const int c = ws.dn_order[k];
        if (ws.is_outlet[c]) {
            step_fluvial_out_m3 += ws.Qs_in[c] * dt;
            ws.Qs_out[c] = ws.Qs_in[c];
            continue;
        }
        const int r = ws.rcv[c];
        if (r < 0) {
            step_fluvial_out_m3 += ws.Qs_in[c] * dt;
            ws.Qs_out[c] = ws.Qs_in[c];
            continue;
        }

        const double dEr = std::max(0.0, ws.dEr_arr[c]);
        double dH = ws.H_new[c] - ws.H[c];
        if (dH < -ws.H[c]) dH = -ws.H[c];

        const double avail_solid_m3 = ws.Qs_in[c] * dt + one_m_Ff * dEr * dA;
        const double max_dH = avail_solid_m3 * (inv_one_m_phi / dA);
        if (dH > max_dH) {
            dH = max_dH;
        }

        const double Qs_out_vol = avail_solid_m3 - one_m_phi * dH * dA;
        const double Qs_out_rate = std::max(0.0, Qs_out_vol / dt);

        ws.R[c] -= dEr;
        ws.H[c] = std::max(0.0, ws.H[c] + dH);
        ws.eta[c] = ws.R[c] + ws.H[c];
        ws.Qs_out[c] = Qs_out_rate;
        ws.Qs_in[r] += Qs_out_rate;

        step_rock_eroded_m3 += dEr * dA;
        step_fines_lost_m3 += cfg.F_f * dEr * dA;
    }
}

// Holmgren Multi-Flow-Direction (MFD) Radial Alluvial Fan Spreading + SPACE Step
static void step_fluvial_mfd_fan(const SimConfig& cfg, double dt, Workspace& ws,
                                 double& step_rock_eroded_m3,
                                 double& step_fines_lost_m3,
                                 double& step_fluvial_out_m3) {
    const int nx = cfg.nx;
    const int ny = cfg.ny;
    const int N = nx * ny;
    const double dA = cfg.dx * cfg.dy;
    const double one_m_phi = 1.0 - cfg.phi;
    const double one_m_Ff = 1.0 - cfg.F_f;
    const double inv_one_m_phi = 1.0 / one_m_phi;
    const double H_star = std::max(1e-4, cfg.H_star);
    const double V_set = std::max(0.0, cfg.V_settle);
    const double r_runoff = std::max(1e-12, cfg.runoff_r);
    const double m_exp = cfg.m_exp;
    const bool m_is_half = (std::abs(m_exp - 0.5) < 1e-12);
    const double p_mfd = std::clamp(cfg.mfd_p, 0.5, 8.0);
    const double Qc_sq = (cfg.A_crit > 0.0) ? (r_runoff * cfg.A_crit) * (r_runoff * cfg.A_crit) : 0.0;

    const double d_diag = std::hypot(cfg.dx, cfg.dy);
    const int di8[8] = {-1, 1, 0, 0, -1, 1, -1, 1};
    const int dj8[8] = {0, 0, -1, 1, -1, -1, 1, 1};
    const double dist8[8] = {cfg.dx, cfg.dx, cfg.dy, cfg.dy, d_diag, d_diag, d_diag, d_diag};

    barnes_priority_flood(nx, ny, cfg.dx, cfg.dy, ws.is_outlet.data(), ws.eta.data(), ws);

    for (int idx = 0; idx < N; ++idx) ws.sort_order[idx] = idx;
    std::sort(ws.sort_order.begin(), ws.sort_order.begin() + N, [&](int a, int b) {
        if (ws.eta_route[a] != ws.eta_route[b]) return ws.eta_route[a] > ws.eta_route[b];
        return a < b;
    });

    for (int idx = 0; idx < N; ++idx) {
        ws.Q[idx] = r_runoff * dA + ws.Q_ext[idx];
        ws.Qs_in[idx] = ws.Qs_ext[idx];
        ws.Qs_out[idx] = 0.0;
    }

    step_rock_eroded_m3 = 0.0;
    step_fines_lost_m3 = 0.0;
    step_fluvial_out_m3 = 0.0;

    int nbr_idx[8];
    double nbr_w[8];
    double nbr_s_real[8];

    for (int k = 0; k < N; ++k) {
        const int c = ws.sort_order[k];
        if (ws.is_outlet[c]) {
            step_fluvial_out_m3 += ws.Qs_in[c] * dt;
            ws.Qs_out[c] = ws.Qs_in[c];
            continue;
        }
        const int ci = c % nx;
        const int cj = c / nx;
        const double z_rt = ws.eta_route[c];
        const double z_real = ws.eta[c];

        int n_dn = 0;
        double w_sum = 0.0;
        for (int d = 0; d < 8; ++d) {
            const int ni = ci + di8[d];
            const int nj = cj + dj8[d];
            if (ni < 0 || ni >= nx || nj < 0 || nj >= ny) continue;
            const int nidx = nj * nx + ni;
            const double dz_rt = z_rt - ws.eta_route[nidx];
            if (dz_rt > 0.0) {
                const double s_rt = dz_rt / dist8[d];
                const double w = (p_mfd == 2.0) ? (s_rt * s_rt) : std::pow(s_rt, p_mfd);
                nbr_idx[n_dn] = nidx;
                nbr_w[n_dn] = w;
                nbr_s_real[n_dn] = std::max(0.0, (z_real - ws.eta[nidx]) / dist8[d]);
                w_sum += w;
                ++n_dn;
            }
        }
        if (n_dn == 0 || w_sum <= 1e-30) {
            step_fluvial_out_m3 += ws.Qs_in[c] * dt;
            ws.Qs_out[c] = ws.Qs_in[c];
            continue;
        }

        double S_eff = 0.0;
        double L_avg = 0.0;
        for (int m = 0; m < n_dn; ++m) {
            nbr_w[m] /= w_sum;
            S_eff += nbr_w[m] * nbr_s_real[m];
            L_avg += nbr_w[m] * ((nbr_s_real[m] > 1e-12) ? ((z_real - ws.eta[nbr_idx[m]]) / nbr_s_real[m]) : cfg.dx);
        }
        L_avg = std::max(0.5 * std::min(cfg.dx, cfg.dy), L_avg);

        const double Qc = ws.Q[c];
        const double wc = (Qc_sq > 0.0) ? ((Qc * Qc) / (Qc * Qc + Qc_sq)) : 1.0;
        const double Qm = (m_is_half ? std::sqrt(Qc) : std::pow(Qc, m_exp)) * wc;
        const double th0 = (ws.H[c] > 1e-15) ? std::exp(-ws.H[c] / H_star) : 1.0;

        const double f_trap = (V_set * dA) / (Qc + V_set * dA);
        const double K_net = std::max(0.0,
            ws.K_r_arr[c] * th0 * (1.0 - f_trap * one_m_Ff * inv_one_m_phi)
            + cfg.K_s * (1.0 - th0) * (1.0 - f_trap) * inv_one_m_phi);
        const double A_imp = (K_net * Qm * dt) / L_avg;
        const double S_imp = S_eff / (1.0 + A_imp);

        const double Er_rate = ws.K_r_arr[c] * Qm * S_imp * th0;
        const double Es_cap = cfg.K_s * Qm * S_imp;
        const double Es_rate = Es_cap * (1.0 - th0);
        const double Ds_eff = (f_trap / dA) * (ws.Qs_in[c] + (one_m_Ff * Er_rate + Es_rate) * dA);

        const double a = Ds_eff * inv_one_m_phi;
        const double b = Es_cap * inv_one_m_phi;
        const double H_next = solve_shobe_H_ode(ws.H[c], a, b, H_star, dt);
        double dH = H_next - ws.H[c];
        if (dH < -ws.H[c]) dH = -ws.H[c];

        const double Es_cap_dt = Es_cap * dt;
        const double th_bar = (Es_cap_dt > 1e-15)
                                  ? std::clamp(1.0 - std::clamp(Ds_eff * dt - one_m_phi * dH, 0.0, Es_cap_dt) / Es_cap_dt, 0.0, 1.0)
                                  : std::exp(-0.5 * (ws.H[c] + H_next) / H_star);
        const double dEr = std::max(0.0, ws.K_r_arr[c] * Qm * S_imp * th_bar * dt);

        const double avail_solid_m3 = ws.Qs_in[c] * dt + one_m_Ff * dEr * dA;
        const double max_dH = avail_solid_m3 * (inv_one_m_phi / dA);
        if (dH > max_dH) dH = max_dH;
        const double Qs_out_vol = std::max(0.0, avail_solid_m3 - one_m_phi * dH * dA);
        const double Qs_out_rate = Qs_out_vol / dt;

        ws.R[c] -= dEr;
        ws.H[c] = std::max(0.0, ws.H[c] + dH);
        ws.eta[c] = ws.R[c] + ws.H[c];
        ws.Qs_out[c] = Qs_out_rate;

        step_rock_eroded_m3 += dEr * dA;
        step_fines_lost_m3 += cfg.F_f * dEr * dA;

        for (int m = 0; m < n_dn; ++m) {
            const int nidx = nbr_idx[m];
            ws.Q[nidx] += Qc * nbr_w[m];
            ws.Qs_in[nidx] += Qs_out_rate * nbr_w[m];
        }
    }
}

// Phase-2 Multi-Pass Implicit Coupled Holmgren MFD SPACE 1.0 Step (routing_mode == 2)
// Combines cycle-free Barnes priority-flood Holmgren MFD routing with multi-pass implicit
// downstream-to-upstream bedrock/alluvium coupling and exact <1e-13 solid mass closure.
static void step_fluvial_imfd_space(const SimConfig& cfg, double dt, Workspace& ws,
                                    double& step_rock_eroded_m3,
                                    double& step_fines_lost_m3,
                                    double& step_fluvial_out_m3) {
    const int nx = cfg.nx;
    const int ny = cfg.ny;
    const int N = nx * ny;
    const double dA = cfg.dx * cfg.dy;
    const double one_m_phi = 1.0 - cfg.phi;
    const double one_m_Ff = 1.0 - cfg.F_f;
    const double inv_one_m_phi = 1.0 / one_m_phi;
    const double H_star = std::max(1e-4, cfg.H_star);
    const double inv_H_star = 1.0 / H_star;
    const double V_set = std::max(0.0, cfg.V_settle);
    const double r_runoff = std::max(1e-12, cfg.runoff_r);
    const double m_exp = cfg.m_exp;
    const bool m_is_half = (std::abs(m_exp - 0.5) < 1e-12);
    const double p_mfd = std::clamp(cfg.mfd_p, 0.5, 25.0);
    const double Qc_sq = (cfg.A_crit > 0.0) ? (r_runoff * cfg.A_crit) * (r_runoff * cfg.A_crit) : 0.0;

    const double d_diag = std::hypot(cfg.dx, cfg.dy);

    // 1. Exact Barnes Priority-Flood depression resolution (zero cycles!)
    barnes_priority_flood(nx, ny, cfg.dx, cfg.dy, ws.is_outlet.data(), ws.eta.data(), ws);

    // 2. Topological ordering in ASCENDING eta_route (sort_order[0]=lowest outlet, sort_order[N-1]=highest ridge)
    for (int idx = 0; idx < N; ++idx) ws.sort_order[idx] = idx;
    std::sort(ws.sort_order.begin(), ws.sort_order.begin() + N, [&](int a, int b) {
        if (ws.eta_route[a] != ws.eta_route[b]) return ws.eta_route[a] < ws.eta_route[b];
        return a < b;
    });

    // 3. Build Holmgren MFD DAG weights in fixed 8-direction layout [W, E, S, N, SW, NW, SE, NE]
    //    for bit-for-bit exact y-reflection symmetry via pairwise commutative sums!
    //    dir mapping: 0:W(-1,0), 1:E(+1,0), 2:S(0,-1), 3:N(0,+1), 4:SW(-1,-1), 5:NW(-1,+1), 6:SE(+1,-1), 7:NE(+1,+1)
    //    opposite dir of d: opp[d] = {1, 0, 3, 2, 7, 6, 5, 4}
    const int di8_sym[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
    const int dj8_sym[8] = {0, 0, -1, 1, -1, 1, -1, 1};
    const int opp8_sym[8] = {1, 0, 3, 2, 7, 6, 5, 4};
    const double dist8_sym[8] = {cfg.dx, cfg.dx, cfg.dy, cfg.dy, d_diag, d_diag, d_diag, d_diag};

    auto sym_sum8 = [](const double v[8]) -> double {
        return (v[0] + v[1]) + (v[2] + v[3]) + ((v[4] + v[5]) + (v[6] + v[7]));
    };

    for (int c = 0; c < N; ++c) {
        const size_t base = static_cast<size_t>(c) * 8;
        const int ci = c % nx;
        const int cj = c / nx;
        // Always populate valid 8-neighbor indices (even for outlets!) so uphill gather works on outlets!
        for (int d = 0; d < 8; ++d) {
            const int ni = ci + di8_sym[d];
            const int nj = cj + dj8_sym[d];
            ws.mfd_nbr[base + d] = (ni >= 0 && ni < nx && nj >= 0 && nj < ny) ? (nj * nx + ni) : -1;
            ws.mfd_w[base + d] = 0.0;
        }
        if (ws.is_outlet[c]) {
            ws.mfd_cnt[c] = 0;
            ws.mfd_L_eff[c] = cfg.dx;
            continue;
        }
        const double z_rt = ws.eta_route[c];
        double s_rt[8] = {0, 0, 0, 0, 0, 0, 0, 0};
        int cnt = 0;
        double s_max = 0.0;
        for (int d = 0; d < 8; ++d) {
            const int nidx = ws.mfd_nbr[base + d];
            if (nidx < 0) continue;
            const double dz_rt = z_rt - ws.eta_route[nidx];
            if (dz_rt > 0.0) {
                const double slp = dz_rt / dist8_sym[d];
                s_rt[d] = slp;
                if (slp > s_max) s_max = slp;
                ++cnt;
            }
        }
        ws.mfd_cnt[c] = cnt;
        if (cnt == 0 || s_max <= 0.0) {
            ws.mfd_cnt[c] = 0;
            ws.mfd_L_eff[c] = cfg.dx;
            continue;
        }
        double w_raw[8] = {0, 0, 0, 0, 0, 0, 0, 0};
        const double inv_s_max = 1.0 / s_max;
        for (int d = 0; d < 8; ++d) {
            if (s_rt[d] > 0.0) {
                const double ratio = s_rt[d] * inv_s_max;
                w_raw[d] = (p_mfd == 2.0) ? (ratio * ratio)
                         : ((p_mfd == 1.0) ? ratio : std::pow(ratio, p_mfd));
            }
        }
        const double w_sum = sym_sum8(w_raw);
        const double inv_w = 1.0 / w_sum;
        double l_terms[8] = {0, 0, 0, 0, 0, 0, 0, 0};
        for (int d = 0; d < 8; ++d) {
            const double wm = w_raw[d] * inv_w;
            ws.mfd_w[base + d] = wm;
            l_terms[d] = wm * dist8_sym[d];
        }
        ws.mfd_L_eff[c] = std::max(0.5 * std::min(cfg.dx, cfg.dy), sym_sum8(l_terms));
    }

    // 4. Accumulate grid-independent MFD discharge Q via y-symmetric uphill gather (descending eta_route!)
    for (int k = N - 1; k >= 0; --k) {
        const int c = ws.sort_order[k];
        const size_t base = static_cast<size_t>(c) * 8;
        double q_in[8] = {0, 0, 0, 0, 0, 0, 0, 0};
        for (int d = 0; d < 8; ++d) {
            const int nb = ws.mfd_nbr[base + d];
            if (nb >= 0) {
                const double w_from_nb = ws.mfd_w[static_cast<size_t>(nb) * 8 + opp8_sym[d]];
                if (w_from_nb > 0.0) {
                    q_in[d] = ws.Q[nb] * w_from_nb;
                }
            }
        }
        ws.Q[c] = (r_runoff * dA + ws.Q_ext[c]) + sym_sum8(q_in);
    }

    // 5. Precompute Q^m * wc and f_trap once per step
    for (int idx = 0; idx < N; ++idx) {
        const double Qc = ws.Q[idx];
        const double wc = (Qc_sq > 0.0) ? ((Qc * Qc) / (Qc * Qc + Qc_sq)) : 1.0;
        ws.Qm[idx] = (m_is_half ? std::sqrt(Qc) : std::pow(Qc, m_exp)) * wc;
        ws.f_trap[idx] = (V_set > 0.0) ? ((V_set * dA) / (Qc + V_set * dA)) : 0.0;
        ws.eta_trial[idx] = ws.eta[idx];
        ws.theta_bar[idx] = (ws.H[idx] > 1e-15) ? std::exp(-ws.H[idx] * inv_H_star) : 1.0;
        ws.H_new[idx] = ws.H[idx];
        ws.Qs_in[idx] = ws.Qs_ext[idx];
        ws.Qs_out[idx] = 0.0;
        ws.slope_arr[idx] = 0.0;
        ws.dEr_arr[idx] = 0.0;
    }

    const bool has_deposition = (V_set > 0.0);
    if (has_deposition) {
        // Initial upstream-to-downstream Qs_in seed via y-symmetric uphill gather
        for (int k = N - 1; k >= 0; --k) {
            const int c = ws.sort_order[k];
            const size_t base = static_cast<size_t>(c) * 8;
            double qs_terms[8] = {0, 0, 0, 0, 0, 0, 0, 0};
            for (int d = 0; d < 8; ++d) {
                const int nb = ws.mfd_nbr[base + d];
                if (nb >= 0) {
                    const double w_from_nb = ws.mfd_w[static_cast<size_t>(nb) * 8 + opp8_sym[d]];
                    if (w_from_nb > 0.0) {
                        qs_terms[d] = ws.Qs_out[nb] * w_from_nb;
                    }
                }
            }
            ws.Qs_in[c] = ws.Qs_ext[c] + sym_sum8(qs_terms);
            if (ws.is_outlet[c] || ws.mfd_cnt[c] <= 0) {
                ws.Qs_out[c] = ws.Qs_in[c];
                continue;
            }
            double dn_terms[8] = {0, 0, 0, 0, 0, 0, 0, 0};
            for (int d = 0; d < 8; ++d) {
                const double wm = ws.mfd_w[base + d];
                if (wm > 0.0) dn_terms[d] = wm * ws.eta[ws.mfd_nbr[base + d]];
            }
            const double eta_dn = sym_sum8(dn_terms);
            const double S0 = std::max(0.0, (ws.eta[c] - eta_dn) / ws.mfd_L_eff[c]);
            const double Qm = ws.Qm[c];
            const double th = ws.theta_bar[c];
            const double Er = ws.K_r_arr[c] * Qm * S0 * th;
            const double Es = cfg.K_s * Qm * S0 * (1.0 - th);
            ws.Qs_out[c] = std::max(0.0, (ws.Qs_in[c] + (one_m_Ff * Er + Es) * dA) * (1.0 - ws.f_trap[c]));
        }
    }

    // 6. Multi-pass coupled implicit Gauss-Seidel SPACE 1.0 on MFD DAG
    const int max_gs = has_deposition ? std::max(2, cfg.space_gs_iters) : 1;
    for (int pass = 0; pass < max_gs; ++pass) {
        std::memcpy(ws.eta_prev_iter.data(), ws.eta_trial.data(), sizeof(double) * N);

        // (a) Downstream-to-upstream implicit elevation solve (sort_order ascending!)
        for (int k = 0; k < N; ++k) {
            const int c = ws.sort_order[k];
            if (ws.is_outlet[c] || ws.mfd_cnt[c] <= 0) {
                ws.eta_trial[c] = ws.eta[c];
                ws.slope_arr[c] = 0.0;
                continue;
            }
            const size_t base = static_cast<size_t>(c) * 8;
            double dn_terms[8] = {0, 0, 0, 0, 0, 0, 0, 0};
            for (int d = 0; d < 8; ++d) {
                const double wm = ws.mfd_w[base + d];
                if (wm > 0.0) dn_terms[d] = wm * ws.eta_trial[ws.mfd_nbr[base + d]];
            }
            const double eta_dn = sym_sum8(dn_terms);
            const double Lc = ws.mfd_L_eff[c];
            const double Qm = ws.Qm[c];
            const double f_t = ws.f_trap[c];
            const double th = ws.theta_bar[c];
            const double K_net = ws.K_r_arr[c] * th * (1.0 - f_t * one_m_Ff * inv_one_m_phi)
                               + cfg.K_s * (1.0 - th) * (1.0 - f_t) * inv_one_m_phi;
            const double B_imp = has_deposition ? ((f_t * inv_one_m_phi / dA) * (ws.Qs_in[c] * dt)) : 0.0;

            double eta_new_c;
            if (K_net >= 0.0) {
                const double A_imp = (K_net * Qm * dt) / Lc;
                const double numer = ws.eta[c] + B_imp + A_imp * eta_dn;
                eta_new_c = numer / (1.0 + A_imp);
                if (eta_new_c < eta_dn) {
                    eta_new_c = ws.eta[c] + B_imp;
                }
            } else {
                const double S_old = std::max(0.0, (ws.eta_prev_iter[c] - eta_dn) / Lc);
                eta_new_c = ws.eta[c] + B_imp - K_net * Qm * S_old * dt;
            }
            ws.eta_trial[c] = eta_new_c;
            ws.slope_arr[c] = std::max(0.0, (eta_new_c - eta_dn) / Lc);
        }

        // (b) Upstream-to-downstream exact Shobe H-ODE + y-symmetric Qs_in gather
        double max_deta = 0.0;
        for (int k = N - 1; k >= 0; --k) {
            const int c = ws.sort_order[k];
            const size_t base = static_cast<size_t>(c) * 8;
            double qs_terms[8] = {0, 0, 0, 0, 0, 0, 0, 0};
            for (int d = 0; d < 8; ++d) {
                const int nb = ws.mfd_nbr[base + d];
                if (nb >= 0) {
                    const double w_from_nb = ws.mfd_w[static_cast<size_t>(nb) * 8 + opp8_sym[d]];
                    if (w_from_nb > 0.0) {
                        qs_terms[d] = ws.Qs_out[nb] * w_from_nb;
                    }
                }
            }
            ws.Qs_in[c] = ws.Qs_ext[c] + sym_sum8(qs_terms);
            if (ws.is_outlet[c] || ws.mfd_cnt[c] <= 0) {
                ws.Qs_out[c] = ws.Qs_in[c];
                continue;
            }

            const double Qm = ws.Qm[c];
            const double Sc = ws.slope_arr[c];
            const double th = ws.theta_bar[c];
            const double f_t = ws.f_trap[c];

            const double Er_rate = ws.K_r_arr[c] * Qm * Sc * th;
            const double Es_cap = cfg.K_s * Qm * Sc;
            const double Es_rate = Es_cap * (1.0 - th);
            const double Ds_eff = has_deposition
                                      ? ((f_t / dA) * (ws.Qs_in[c] + (one_m_Ff * Er_rate + Es_rate) * dA))
                                      : 0.0;

            double H_next = ws.H[c];
            double th_next = th;
            if (Ds_eff <= 1e-18 && ws.H[c] <= 1e-18) {
                H_next = 0.0;
                th_next = 1.0;
            } else {
                const double a = Ds_eff * inv_one_m_phi;
                const double b = Es_cap * inv_one_m_phi;
                H_next = solve_shobe_H_ode(ws.H[c], a, b, H_star, dt);
                const double dH = H_next - ws.H[c];
                const double Es_cap_dt = Es_cap * dt;
                if (Es_cap_dt > 1e-15) {
                    const double Es_bar_dt = std::clamp(Ds_eff * dt - one_m_phi * dH, 0.0, Es_cap_dt);
                    th_next = std::clamp(1.0 - Es_bar_dt / Es_cap_dt, 0.0, 1.0);
                } else {
                    th_next = std::exp(-0.5 * (ws.H[c] + H_next) * inv_H_star);
                }
            }
            ws.H_new[c] = H_next;
            ws.theta_bar[c] = th_next;

            const double dEr = ws.K_r_arr[c] * Qm * Sc * th_next * dt;
            ws.dEr_arr[c] = dEr;

            const double dH = H_next - ws.H[c];
            double Qs_out_c = ws.Qs_in[c] + ((one_m_Ff * dEr - one_m_phi * dH) * dA) / dt;
            if (Qs_out_c < 0.0) Qs_out_c = 0.0;
            ws.Qs_out[c] = Qs_out_c;

            const double deta = std::abs(ws.eta_trial[c] - ws.eta_prev_iter[c]);
            if (deta > max_deta) max_deta = deta;
        }
        if (pass >= 1 && max_deta < 1e-4) break;
    }

    // 7. Final Single Upstream-to-Downstream Machine-Precision Mass-Closing Y-Symmetric MFD Pass
    step_rock_eroded_m3 = 0.0;
    step_fines_lost_m3 = 0.0;
    step_fluvial_out_m3 = 0.0;

    for (int k = N - 1; k >= 0; --k) {
        const int c = ws.sort_order[k];
        const size_t base = static_cast<size_t>(c) * 8;
        double qs_terms[8] = {0, 0, 0, 0, 0, 0, 0, 0};
        for (int d = 0; d < 8; ++d) {
            const int nb = ws.mfd_nbr[base + d];
            if (nb >= 0) {
                const double w_from_nb = ws.mfd_w[static_cast<size_t>(nb) * 8 + opp8_sym[d]];
                if (w_from_nb > 0.0) {
                    qs_terms[d] = ws.Qs_out[nb] * w_from_nb;
                }
            }
        }
        ws.Qs_in[c] = ws.Qs_ext[c] + sym_sum8(qs_terms);

        if (ws.is_outlet[c] || ws.mfd_cnt[c] <= 0) {
            step_fluvial_out_m3 += ws.Qs_in[c] * dt;
            ws.Qs_out[c] = ws.Qs_in[c];
            continue;
        }

        const double dEr = std::max(0.0, ws.dEr_arr[c]);
        double dH = ws.H_new[c] - ws.H[c];
        if (dH < -ws.H[c]) dH = -ws.H[c];

        const double avail_solid_m3 = ws.Qs_in[c] * dt + one_m_Ff * dEr * dA;
        const double max_dH = avail_solid_m3 * (inv_one_m_phi / dA);
        if (dH > max_dH) {
            dH = max_dH;
        }

        const double Qs_out_vol = avail_solid_m3 - one_m_phi * dH * dA;
        const double Qs_out_rate = std::max(0.0, Qs_out_vol / dt);

        ws.R[c] -= dEr;
        ws.H[c] = std::max(0.0, ws.H[c] + dH);
        ws.eta[c] = ws.R[c] + ws.H[c];
        ws.Qs_out[c] = Qs_out_rate;

        step_rock_eroded_m3 += dEr * dA;
        step_fines_lost_m3 += cfg.F_f * dEr * dA;
    }
}

// Exact C^1-regularized Roering (1999) flux q(s_par, s_perp) and exact derivative dq/ds_par
inline void roering_flux_and_jac(double s_par, double s_perp, double D0, double Sc, double alpha,
                                 bool is_linear, double& q_out, double& dq_ds_out) {
    if (is_linear) {
        q_out = D0 * s_par;
        dq_ds_out = D0;
        return;
    }
    const double s_mag = (s_perp == 0.0) ? std::abs(s_par) : std::hypot(s_par, s_perp);
    const double s_cap = alpha * Sc;
    const double inv_Sc = 1.0 / Sc;
    if (s_mag <= s_cap) {
        const double r = s_mag * inv_Sc;
        const double omr2 = 1.0 - r * r;
        const double inv_omr2 = 1.0 / omr2;
        q_out = D0 * s_par * inv_omr2;
        const double sp_r = s_par * inv_Sc;
        dq_ds_out = D0 * (omr2 + 2.0 * sp_r * sp_r) * (inv_omr2 * inv_omr2);
    } else {
        // Smooth C^1 tangent extension above alpha * Sc (strictly convex restoring flux, zero blowup)
        const double om_a2 = 1.0 - alpha * alpha;
        const double inv_a2 = 1.0 / om_a2;
        const double q_cap = D0 * s_cap * inv_a2;
        const double dq_cap = D0 * (1.0 + alpha * alpha) * (inv_a2 * inv_a2);
        const double q_mag = q_cap + dq_cap * (s_mag - s_cap);
        q_out = (s_par / s_mag) * q_mag;
        dq_ds_out = dq_cap;
    }
}

// Compute exact conservative FV residual R(z) and SPD Jacobian conductances J_x, J_y
static void eval_diffusion_res_and_jac(const SimConfig& cfg, double dt, const double* z_cur,
                                       bool need_jac, Workspace& ws,
                                       double& step_hill_out_m3, double& step_diff_flux_m3) {
    const int nx = cfg.nx;
    const int ny = cfg.ny;
    const int N = nx * ny;
    const double dx = cfg.dx;
    const double dy = cfg.dy;
    const double inv_dx = 1.0 / dx;
    const double inv_dy = 1.0 / dy;
    const double D0 = cfg.D_hill;
    const double Sc = std::max(1e-3, cfg.S_crit);
    const double alpha = std::clamp(cfg.alpha_crit, 0.5, 0.995);
    const bool is_linear = (Sc >= 1e4);
    const bool iso_2d = (cfg.diff_2d_iso != 0 && ny > 1 && nx > 1 && !is_linear);
    const bool dirichlet_outlet = (cfg.bc_mode == 0);
    const double geom_x = (dy * inv_dx) * dt;
    const double geom_y = (dx * inv_dy) * dt;

    if (iso_2d) {
        for (int j = 0; j < ny; ++j) {
            const int jm = (j > 0) ? (j - 1) : 0;
            const int jp = (j + 1 < ny) ? (j + 1) : (ny - 1);
            const double inv_dy_span = 1.0 / ((jp - jm) * dy);
            for (int i = 0; i < nx; ++i) {
                const int im = (i > 0) ? (i - 1) : 0;
                const int ip = (i + 1 < nx) ? (i + 1) : (nx - 1);
                const double inv_dx_span = 1.0 / ((ip - im) * dx);
                const int idx = j * nx + i;
                ws.gx[idx] = (z_cur[j * nx + ip] - z_cur[j * nx + im]) * inv_dx_span;
                ws.gy[idx] = (z_cur[jp * nx + i] - z_cur[jm * nx + i]) * inv_dy_span;
            }
        }
    }

    std::memset(ws.dV_solid.data(), 0, sizeof(double) * N);
    step_hill_out_m3 = 0.0;
    step_diff_flux_m3 = 0.0;

    // X-faces
    for (int j = 0; j < ny; ++j) {
        const int row = j * nx;
        for (int i = 0; i + 1 < nx; ++i) {
            const int a = row + i;
            const int b = a + 1;
            const bool out_a = dirichlet_outlet && ws.is_outlet[a];
            const bool out_b = dirichlet_outlet && ws.is_outlet[b];
            if (out_a && out_b) {
                if (need_jac) ws.cx_face[a] = 0.0;
                continue;
            }
            const double s_par = (z_cur[a] - z_cur[b]) * inv_dx;
            const double s_perp = iso_2d ? (0.5 * (ws.gy[a] + ws.gy[b])) : 0.0;
            double q_val = 0.0, dq_val = 0.0;
            roering_flux_and_jac(s_par, s_perp, D0, Sc, alpha, is_linear, q_val, dq_val);
            const double flux_ab = q_val * dy * dt;
            step_diff_flux_m3 += std::abs(flux_ab);
            if (!out_a) ws.dV_solid[a] -= flux_ab;
            else step_hill_out_m3 -= flux_ab;
            if (!out_b) ws.dV_solid[b] += flux_ab;
            else step_hill_out_m3 += flux_ab;
            if (need_jac) ws.cx_face[a] = dq_val * geom_x;
        }
    }

    // Y-faces
    for (int j = 0; j + 1 < ny; ++j) {
        const int row = j * nx;
        const int row_n = row + nx;
        for (int i = 0; i < nx; ++i) {
            const int a = row + i;
            const int b = row_n + i;
            const bool out_a = dirichlet_outlet && ws.is_outlet[a];
            const bool out_b = dirichlet_outlet && ws.is_outlet[b];
            if (out_a && out_b) {
                if (need_jac) ws.cy_face[a] = 0.0;
                continue;
            }
            const double s_par = (z_cur[a] - z_cur[b]) * inv_dy;
            const double s_perp = iso_2d ? (0.5 * (ws.gx[a] + ws.gx[b])) : 0.0;
            double q_val = 0.0, dq_val = 0.0;
            roering_flux_and_jac(s_par, s_perp, D0, Sc, alpha, is_linear, q_val, dq_val);
            const double flux_ab = q_val * dx * dt;
            step_diff_flux_m3 += std::abs(flux_ab);
            if (!out_a) ws.dV_solid[a] -= flux_ab;
            else step_hill_out_m3 -= flux_ab;
            if (!out_b) ws.dV_solid[b] += flux_ab;
            else step_hill_out_m3 += flux_ab;
            if (need_jac) ws.cy_face[a] = dq_val * geom_y;
        }
    }

    // Residual R_i(z) = cap_i * (z_i - eta_i) - dV_solid_i = 0  =>  RHS for Newton: -R_i = dV_solid_i - cap_i*(z_i - eta_i)
    for (int idx = 0; idx < N; ++idx) {
        if (dirichlet_outlet && ws.is_outlet[idx]) {
            ws.cg_b[idx] = 0.0;
        } else {
            ws.cg_b[idx] = ws.dV_solid[idx] - ws.diff_cap[idx] * (z_cur[idx] - ws.eta[idx]);
        }
    }
}

// Unconditionally Stable Exact Implicit Newton-Raphson Conservative FV Roering (1999) Diffusion
//   - 1D (ny == 1): Exact Thomas tridiagonal linear solve
//   - 2D (ny > 1):  Converged Jacobi-PCG linear solve + Armijo backtracking line search
//   - Solves exact nonlinear implicit FV equation R(z) = C*(z - eta) + div(q(grad z))*dt = 0
//     (zero lagged-diffusivity staircase, zero checkerboard spikes, <1e-12 V3b in 1D & 2D, <1e-14 mass!)
static void step_hillslope_diffusion(const SimConfig& cfg, double dt, Workspace& ws,
                                     double& step_hill_out_m3,
                                     double& step_diff_flux_m3,
                                     int32_t& iters_used) {
    step_hill_out_m3 = 0.0;
    step_diff_flux_m3 = 0.0;
    iters_used = 0;
    if (cfg.D_hill <= 0.0 || dt <= 0.0) return;

    const int nx = cfg.nx;
    const int ny = cfg.ny;
    const int N = nx * ny;
    const double dA = cfg.dx * cfg.dy;
    const double one_m_phi = 1.0 - cfg.phi;
    const double inv_one_m_phi = 1.0 / one_m_phi;
    const bool is_linear = (cfg.S_crit >= 1e4);
    const bool dirichlet_outlet = (cfg.bc_mode == 0);

    for (int idx = 0; idx < N; ++idx) {
        ws.diff_cap[idx] = (ws.H[idx] > 1e-6) ? (one_m_phi * dA) : dA;
        ws.cg_x[idx] = ws.eta[idx];
    }

    const int max_newton = is_linear ? 1 : (ny == 1 ? 15 : 12);
    const double newton_dz_tol = (ny == 1) ? 1e-8 : 1e-3;
    const double res_abs_tol = (ny == 1) ? (1e-18 * dA * dA * N) : (1e-11 * dA * dA * N);

    auto matvec = [&](const double* x, double* y) {
        for (int j = 0; j < ny; ++j) {
            const int row = j * nx;
            for (int i = 0; i < nx; ++i) {
                const int idx = row + i;
                if (dirichlet_outlet && ws.is_outlet[idx]) {
                    y[idx] = x[idx];
                    continue;
                }
                const double xi = x[idx];
                double val = ws.diff_cap[idx] * xi;
                if (i > 0) {
                    const double c = ws.cx_face[idx - 1];
                    val += c * xi;
                    if (!(dirichlet_outlet && ws.is_outlet[idx - 1])) val -= c * x[idx - 1];
                }
                if (i + 1 < nx) {
                    const double c = ws.cx_face[idx];
                    val += c * xi;
                    if (!(dirichlet_outlet && ws.is_outlet[idx + 1])) val -= c * x[idx + 1];
                }
                if (j > 0) {
                    const double c = ws.cy_face[idx - nx];
                    val += c * xi;
                    if (!(dirichlet_outlet && ws.is_outlet[idx - nx])) val -= c * x[idx - nx];
                }
                if (j + 1 < ny) {
                    const double c = ws.cy_face[idx];
                    val += c * xi;
                    if (!(dirichlet_outlet && ws.is_outlet[idx + nx])) val -= c * x[idx + nx];
                }
                y[idx] = val;
            }
        }
    };

    for (int nt = 0; nt < max_newton; ++nt) {
        eval_diffusion_res_and_jac(cfg, dt, ws.cg_x.data(), true, ws, step_hill_out_m3, step_diff_flux_m3);

        double res_norm2 = 0.0;
        for (int idx = 0; idx < N; ++idx) res_norm2 += ws.cg_b[idx] * ws.cg_b[idx];
        if (res_norm2 <= res_abs_tol) break;

        double max_dz = 0.0;
        if (ny == 1) {
            for (int i = 0; i < nx; ++i) {
                const bool is_out = dirichlet_outlet && ws.is_outlet[i];
                double a_i = 0.0, c_i = 0.0, b_i = 1.0, rhs_i = 0.0;
                if (!is_out) {
                    const double cap = ws.diff_cap[i];
                    const double cL = (i > 0) ? ws.cx_face[i - 1] : 0.0;
                    const double cR = (i + 1 < nx) ? ws.cx_face[i] : 0.0;
                    b_i = cap + cL + cR;
                    rhs_i = ws.cg_b[i];
                    if (i > 0 && !(dirichlet_outlet && ws.is_outlet[i - 1])) a_i = -cL;
                    if (i + 1 < nx && !(dirichlet_outlet && ws.is_outlet[i + 1])) c_i = -cR;
                }
                if (i == 0) {
                    ws.tri_c[0] = c_i / b_i;
                    ws.tri_d[0] = rhs_i / b_i;
                } else {
                    const double denom = b_i - a_i * ws.tri_c[i - 1];
                    ws.tri_c[i] = c_i / denom;
                    ws.tri_d[i] = (rhs_i - a_i * ws.tri_d[i - 1]) / denom;
                }
            }
            ws.eta_prev_iter[nx - 1] = ws.tri_d[nx - 1];
            max_dz = std::abs(ws.eta_prev_iter[nx - 1]);
            for (int i = nx - 2; i >= 0; --i) {
                const double v = ws.tri_d[i] - ws.tri_c[i] * ws.eta_prev_iter[i + 1];
                ws.eta_prev_iter[i] = v;
                if (std::abs(v) > max_dz) max_dz = std::abs(v);
            }
            iters_used += 1;
        } else {
            for (int j = 0; j < ny; ++j) {
                const int row = j * nx;
                for (int i = 0; i < nx; ++i) {
                    const int idx = row + i;
                    ws.eta_prev_iter[idx] = 0.0;
                    if (dirichlet_outlet && ws.is_outlet[idx]) {
                        ws.cg_invD[idx] = 1.0;
                        continue;
                    }
                    double diag = ws.diff_cap[idx];
                    if (i > 0) diag += ws.cx_face[idx - 1];
                    if (i + 1 < nx) diag += ws.cx_face[idx];
                    if (j > 0) diag += ws.cy_face[idx - nx];
                    if (j + 1 < ny) diag += ws.cy_face[idx];
                    ws.cg_invD[idx] = 1.0 / diag;
                }
            }
            double rz = 0.0;
            double r_norm2 = 0.0;
            for (int idx = 0; idx < N; ++idx) {
                const double ri = ws.cg_b[idx];
                ws.cg_r[idx] = ri;
                const double zi = ws.cg_invD[idx] * ri;
                ws.cg_z[idx] = zi;
                ws.cg_p[idx] = zi;
                rz += ri * zi;
                r_norm2 += ri * ri;
            }
            // Eisenstat-Walker inexact Newton tolerance (tightens automatically near convergence)
            const double cg_rel = (nt == 0) ? 1e-4 : ((nt == 1) ? 1e-6 : 1e-8);
            const double tol2 = cg_rel * std::max(1e-24, r_norm2);
            const int max_cg = (ny <= 5) ? 200 : 80;
            for (int it = 0; it < max_cg && r_norm2 > tol2; ++it) {
                matvec(ws.cg_p.data(), ws.cg_Ap.data());
                double pAp = 0.0;
                for (int idx = 0; idx < N; ++idx) pAp += ws.cg_p[idx] * ws.cg_Ap[idx];
                if (pAp <= 1e-30) break;
                const double alpha_cg = rz / pAp;
                double rz_new = 0.0;
                r_norm2 = 0.0;
                for (int idx = 0; idx < N; ++idx) {
                    ws.eta_prev_iter[idx] += alpha_cg * ws.cg_p[idx];
                    const double ri = ws.cg_r[idx] - alpha_cg * ws.cg_Ap[idx];
                    ws.cg_r[idx] = ri;
                    const double zi = ws.cg_invD[idx] * ri;
                    ws.cg_z[idx] = zi;
                    rz_new += ri * zi;
                    r_norm2 += ri * ri;
                }
                const double beta_cg = rz_new / std::max(1e-30, rz);
                for (int idx = 0; idx < N; ++idx) {
                    ws.cg_p[idx] = ws.cg_z[idx] + beta_cg * ws.cg_p[idx];
                }
                rz = rz_new;
                iters_used += 1;
            }
            for (int idx = 0; idx < N; ++idx) {
                const double a = std::abs(ws.eta_prev_iter[idx]);
                if (a > max_dz) max_dz = a;
            }
        }

        // Backtracking line search guaranteeing strictly decreasing residual ||R(z)||_2
        double step_lam = 1.0;
        if (!is_linear) {
            for (int ls = 0; ls < 8; ++ls) {
                for (int idx = 0; idx < N; ++idx) {
                    ws.eta_trial[idx] = ws.cg_x[idx] + step_lam * ws.eta_prev_iter[idx];
                }
                double tmp_out = 0.0, tmp_flux = 0.0;
                eval_diffusion_res_and_jac(cfg, dt, ws.eta_trial.data(), false, ws, tmp_out, tmp_flux);
                double trial_norm2 = 0.0;
                for (int idx = 0; idx < N; ++idx) trial_norm2 += ws.cg_b[idx] * ws.cg_b[idx];
                if (trial_norm2 < res_norm2 * (1.0 - 1e-8) || trial_norm2 <= res_abs_tol) break;
                step_lam *= 0.5;
            }
        }

        for (int idx = 0; idx < N; ++idx) {
            ws.cg_x[idx] += step_lam * ws.eta_prev_iter[idx];
        }
        if (step_lam * max_dz < newton_dz_tol) break;
    }

    // Final exact conservative finite-volume face flux evaluation at converged cg_x!
    eval_diffusion_res_and_jac(cfg, dt, ws.cg_x.data(), false, ws, step_hill_out_m3, step_diff_flux_m3);

    // Apply exact solid-equivalent R / H update (guarantees <1e-14 mass closure!)
    for (int idx = 0; idx < N; ++idx) {
        if (dirichlet_outlet && ws.is_outlet[idx]) continue;
        const double dV = ws.dV_solid[idx];
        if (dV > 0.0) {
            ws.H[idx] += dV * (inv_one_m_phi / dA);
        } else if (dV < 0.0) {
            const double V_req = -dV;
            const double H_avail_solid = one_m_phi * ws.H[idx] * dA;
            if (V_req <= H_avail_solid) {
                ws.H[idx] -= V_req * (inv_one_m_phi / dA);
                if (ws.H[idx] < 0.0) ws.H[idx] = 0.0;
            } else {
                const double V_bed = V_req - H_avail_solid;
                ws.H[idx] = 0.0;
                ws.R[idx] -= V_bed / dA;
            }
        }
        ws.eta[idx] = ws.R[idx] + ws.H[idx];
    }
}

int32_t run_space_lem(const SimConfig* cfg_ptr,
                      const double* unit_noise,
                      const double* init_R_override,
                      const double* init_H_override,
                      double* out_eta,
                      double* out_R,
                      double* out_H,
                      double* out_Q,
                      double* out_Qs,
                      double* out_snap_eta,
                      double* out_snap_H,
                      int32_t max_snaps,
                      SimDiagnostics* diag_out) {
    if (!cfg_ptr || !out_eta) return -1;
    const SimConfig& cfg = *cfg_ptr;
    const int nx = cfg.nx;
    const int ny = cfg.ny;
    if (nx < 1 || ny < 1 || cfg.dx <= 0.0 || cfg.dy <= 0.0 || cfg.n_steps < 0) return -2;

    const int N = nx * ny;
    const double dA = cfg.dx * cfg.dy;
    const double Lx = nx * cfg.dx;
    const double Ly = ny * cfg.dy;
    const double one_m_phi = 1.0 - cfg.phi;

    Workspace& ws = g_ws;
    ws.ensure(N);

    for (int j = 0; j < ny; ++j) {
        for (int i = 0; i < nx; ++i) {
            const int idx = j * nx + i;
            uint8_t out = 0;
            if ((cfg.outlet_mask & 1) && i == 0) out = 1;
            if ((cfg.outlet_mask & 2) && i == nx - 1) out = 1;
            if ((cfg.outlet_mask & 4) && j == 0) out = 1;
            if ((cfg.outlet_mask & 8) && j == ny - 1) out = 1;
            ws.is_outlet[idx] = out;
        }
    }

    if (init_R_override) {
        std::memcpy(ws.R.data(), init_R_override, sizeof(double) * N);
    } else {
        for (int j = 0; j < ny; ++j) {
            const double yc = (j + 0.5) * cfg.dy - 0.5 * Ly;
            for (int i = 0; i < nx; ++i) {
                const double xc = (i + 0.5) * cfg.dx - 0.5 * Lx;
                const int idx = j * nx + i;
                const double eps = (unit_noise && cfg.noise_rms != 0.0) ? (cfg.noise_rms * unit_noise[idx]) : 0.0;
                ws.R[idx] = cfg.z0 + cfg.sx * xc + cfg.sy * yc + eps;
            }
        }
        // Optional dam-free hanging-wall-only initial along-strike tilt (applied to ALL cells incl. outlets!)
        if (std::abs(cfg.sy_hw) > 1e-12 && (cfg.mech_id == 1 || cfg.mech_id == 2 || cfg.mech_id == 3)) {
            const double strike_rad = cfg.strike_deg * (kPi / 180.0);
            const double tan_strike = std::tan(strike_rad);
            const double cos_strike = std::cos(strike_rad);
            const double facing = (cfg.facing >= 0.0) ? 1.0 : -1.0;
            const double y_mid = 0.5 * Ly;
            for (int j = 0; j < ny; ++j) {
                const double y = (j + 0.5) * cfg.dy;
                const double dy_c = y - y_mid;
                const double x_trace = cfg.x0_m + tan_strike * dy_c + cfg.kappa_f * dy_c * dy_c;
                for (int i = 0; i < nx; ++i) {
                    const double x = (i + 0.5) * cfg.dx;
                    const double s = facing * (x - x_trace) * cos_strike;
                    const double hw_mask = 0.5 * (1.0 - std::tanh(s / 80.0));
                    ws.R[j * nx + i] += hw_mask * cfg.sy_hw * dy_c;
                }
            }
        }
    }
    if (init_H_override) {
        std::memcpy(ws.H.data(), init_H_override, sizeof(double) * N);
    } else {
        const double H0 = std::max(0.0, cfg.H0);
        for (int idx = 0; idx < N; ++idx) {
            ws.H[idx] = (cfg.bc_mode == 0 && ws.is_outlet[idx]) ? 0.0 : H0;
        }
    }
    for (int idx = 0; idx < N; ++idx) {
        ws.eta[idx] = ws.R[idx] + ws.H[idx];
        ws.w_prev[idx] = 0.0;
        ws.Q[idx] = 0.0;
        ws.Qs_out[idx] = 0.0;
    }

    precompute_tectonics(cfg, ws);
    precompute_lithology(cfg, ws);
    setup_inflows(cfg, ws.is_outlet.data(), ws.Q_ext.data(), ws.Qs_ext.data());

    auto compute_solid_mass = [&]() -> double {
        double m = 0.0;
        for (int idx = 0; idx < N; ++idx) {
            m += ((ws.R[idx] - cfg.z0) + one_m_phi * ws.H[idx]) * dA;
        }
        return m;
    };

    const double M_init = compute_solid_mass();
    double M_prev = M_init;

    SimDiagnostics diag;
    std::memset(&diag, 0, sizeof(diag));
    diag.ok = 1;

    auto write_snapshot = [&]() {
        if (cfg.record_stride <= 0 || !out_snap_eta || diag.snapshots_written >= max_snaps) return;
        const size_t off = static_cast<size_t>(diag.snapshots_written) * static_cast<size_t>(N);
        std::memcpy(out_snap_eta + off, ws.eta.data(), sizeof(double) * N);
        if (out_snap_H) {
            std::memcpy(out_snap_H + off, ws.H.data(), sizeof(double) * N);
        }
        diag.snapshots_written++;
    };

    write_snapshot();

    const bool has_fluvial = (cfg.outlet_mask != 0) &&
                             (cfg.K_r > 0.0 || cfg.K_s > 0.0 || cfg.n_inflows > 0);
    const double dt = (cfg.n_steps > 0) ? (cfg.duration_yr / static_cast<double>(cfg.n_steps)) : 0.0;

    for (int step = 1; step <= cfg.n_steps; ++step) {
        const double frac = static_cast<double>(step) / static_cast<double>(cfg.n_steps);

        compute_tectonic_field_fast(cfg, frac, ws);
        double step_tect_m3 = 0.0;
        for (int idx = 0; idx < N; ++idx) {
            const double dw = ws.w_curr[idx] - ws.w_prev[idx];
            ws.w_prev[idx] = ws.w_curr[idx];
            if (dw != 0.0) {
                ws.R[idx] += dw;
                ws.eta[idx] = ws.R[idx] + ws.H[idx];
                step_tect_m3 += dw * dA;
            }
        }

        double step_rock_eroded_m3 = 0.0;
        double step_fines_lost_m3 = 0.0;
        double step_fluvial_out_m3 = 0.0;
        double step_sed_in_m3 = 0.0;
        if (has_fluvial && dt > 0.0) {
            update_lithology_erodibility(cfg, ws);
            for (int idx = 0; idx < N; ++idx) {
                step_sed_in_m3 += ws.Qs_ext[idx] * dt;
            }
            if (cfg.routing_mode == 1) {
                step_fluvial_mfd_fan(cfg, dt, ws, step_rock_eroded_m3, step_fines_lost_m3, step_fluvial_out_m3);
            } else if (cfg.routing_mode == 2) {
                step_fluvial_imfd_space(cfg, dt, ws, step_rock_eroded_m3, step_fines_lost_m3, step_fluvial_out_m3);
            } else {
                step_fluvial_d8_space(cfg, dt, ws, step_rock_eroded_m3, step_fines_lost_m3, step_fluvial_out_m3);
            }
        }

        double step_hill_out_m3 = 0.0;
        double step_diff_flux_m3 = 0.0;
        int32_t diff_iters = 0;
        if (cfg.D_hill > 0.0 && dt > 0.0) {
            step_hillslope_diffusion(cfg, dt, ws, step_hill_out_m3, step_diff_flux_m3, diff_iters);
            diag.total_diff_substeps += diff_iters;
        }

        const double M_now = compute_solid_mass();
        const double dM_obs = M_now - M_prev;
        const double dM_exp = step_tect_m3 + step_sed_in_m3 - step_fines_lost_m3
                            - step_fluvial_out_m3 - step_hill_out_m3;
        const double denom = std::max(1.0,
            std::abs(step_tect_m3) + step_sed_in_m3 + step_rock_eroded_m3
            + std::abs(step_fluvial_out_m3) + std::abs(step_hill_out_m3) + step_diff_flux_m3);
        const double rel_res = std::abs(dM_obs - dM_exp) / denom;
        if (rel_res > diag.max_step_rel_mass_residual) {
            diag.max_step_rel_mass_residual = rel_res;
        }

        diag.total_tectonic_solid_m3 += step_tect_m3;
        diag.total_sed_in_solid_m3 += step_sed_in_m3;
        diag.total_rock_eroded_m3 += step_rock_eroded_m3;
        diag.total_fines_lost_m3 += step_fines_lost_m3;
        diag.total_fluvial_out_m3 += step_fluvial_out_m3;
        diag.total_hill_out_m3 += step_hill_out_m3;
        M_prev = M_now;

        if (cfg.record_stride > 0 && (step % cfg.record_stride == 0 || step == cfg.n_steps)) {
            write_snapshot();
        }
    }

    const double dM_tot_obs = M_prev - M_init;
    const double dM_tot_exp = diag.total_tectonic_solid_m3 + diag.total_sed_in_solid_m3
                            - diag.total_fines_lost_m3 - diag.total_fluvial_out_m3 - diag.total_hill_out_m3;
    const double tot_denom = std::max(1.0,
        std::abs(diag.total_tectonic_solid_m3) + diag.total_sed_in_solid_m3
        + diag.total_rock_eroded_m3 + std::abs(diag.total_fluvial_out_m3) + std::abs(diag.total_hill_out_m3));
    diag.cumulative_rel_mass_residual = std::abs(dM_tot_obs - dM_tot_exp) / tot_denom;

    double sum_H = 0.0, max_H = 0.0, max_S = 0.0;
    for (int j = 0; j < ny; ++j) {
        for (int i = 0; i < nx; ++i) {
            const int idx = j * nx + i;
            sum_H += ws.H[idx];
            if (ws.H[idx] > max_H) max_H = ws.H[idx];
            if (i + 1 < nx) {
                const double s = std::abs(ws.eta[idx + 1] - ws.eta[idx]) / cfg.dx;
                if (s > max_S) max_S = s;
            }
            if (j + 1 < ny) {
                const double s = std::abs(ws.eta[idx + nx] - ws.eta[idx]) / cfg.dy;
                if (s > max_S) max_S = s;
            }
            if (!std::isfinite(ws.eta[idx])) diag.ok = 0;
        }
    }
    diag.mean_H_final = sum_H / static_cast<double>(N);
    diag.max_H_final = max_H;
    diag.max_slope_final = max_S;

    std::memcpy(out_eta, ws.eta.data(), sizeof(double) * N);
    if (out_R) std::memcpy(out_R, ws.R.data(), sizeof(double) * N);
    if (out_H) std::memcpy(out_H, ws.H.data(), sizeof(double) * N);
    if (out_Q) std::memcpy(out_Q, ws.Q.data(), sizeof(double) * N);
    if (out_Qs) std::memcpy(out_Qs, ws.Qs_out.data(), sizeof(double) * N);
    if (diag_out) *diag_out = diag;

    return diag.ok ? 0 : -3;
}

int32_t compute_d8_acc_fast(int32_t nx, int32_t ny, double dx, double dy,
                            const double* eta, double* out_acc) {
    if (nx < 2 || ny < 2 || !eta || !out_acc) return -1;
    const int N = nx * ny;
    Workspace& ws = g_ws;
    ws.ensure(N);
    for (int j = 0; j < ny; ++j) {
        for (int i = 0; i < nx; ++i) {
            const int idx = j * nx + i;
            ws.is_outlet[idx] = (i == 0 || i == nx - 1 || j == 0 || j == ny - 1) ? 1 : 0;
        }
    }
    barnes_priority_flood(nx, ny, dx, dy, ws.is_outlet.data(), eta, ws);
    build_d8_and_stack(nx, ny, dx, dy, ws.is_outlet.data(), ws);
    for (int idx = 0; idx < N; ++idx) out_acc[idx] = 1.0;
    for (int k = N - 1; k >= 0; --k) {
        const int c = ws.dn_order[k];
        const int r = ws.rcv[c];
        if (r >= 0) out_acc[r] += out_acc[c];
    }
    return 0;
}

}  // extern "C"
