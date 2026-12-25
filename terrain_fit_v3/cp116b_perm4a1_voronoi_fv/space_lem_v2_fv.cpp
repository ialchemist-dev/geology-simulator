// Standalone C++17 Voronoi-Delaunay Finite-Volume SPACE 1.0 + Roering (1999) Engine
// Scope: PERM_4A-1 (CP116-B / ATT-116-B) — 0 new physical parameters, 0 external C++ deps.
// References:
//   - Shobe, Tucker & Barnhart (2017), GMD 10, 4577-4604 (SPACE 1.0)
//   - Yuan et al. (2019), JGR-ES 124, 1346-1365 (Implicit coupled erosion-deposition)
//   - Barnes, Lehman & Mulla (2014), Computers & Geosciences 62, 117-127 (Priority-Flood)
//   - Roering, Kirchner & Dietrich (1999), WRR 35, 853-870 (Nonlinear critical-slope diffusion)
//   - Shewchuk (1997), Discrete Comput. Geom. 18, 305-363 (Adaptive exact geometric predicates)
//   - Bridson (2007), SIGGRAPH Sketches (Fast Poisson disk sampling)
//
// Strictly forward physical PDEs from independent initial surfaces.
// Zero target DEM injection, zero geometric morphing/blending.
// Must be compiled with -fno-fast-math -fno-math-errno -Wall -Wextra -Werror.

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>
#include <vector>
#ifdef _OPENMP
#include <omp.h>
#endif

extern "C" {

struct SimConfig {
    // Grid & time
    int32_t nx;
    int32_t ny;
    double dx;
    double dy;
    int32_t n_steps;
    double duration_yr;
    int32_t outlet_mask;     // bit0=W(x==0), bit1=E(x==Lx), bit2=S(y==0), bit3=N(y==Ly)
    int32_t bc_mode;         // 0=fixed Dirichlet base-level outlets, 1=closed zero-flux, 2=open
    int32_t routing_mode;    // 2=Multi-Pass Implicit Contour-MFD SPACE 1.0, 3=Hybrid hillslope-to-channel
    double mfd_p;            // MFD exponent (e.g. 1.5 - 4.0)

    // Independent initial surface (ZERO target DEM!)
    double z0;
    double sx;
    double sy;
    double H0;
    double noise_rms;

    // Fluvial SPACE 1.0 physics (SI-geomorphology units: m, yr)
    double runoff_r;
    double K_r;
    double K_s;
    double m_exp;
    double V_settle;
    double H_star;
    double phi;
    double F_f;
    double A_crit;
    int32_t space_gs_iters;

    // Hillslope Nonlinear Diffusion (Roering et al. 1999)
    double D_hill;
    double S_crit;
    double alpha_crit;
    int32_t diff_2d_iso;

    // Tectonic mechanism (0=M0 null, 1=M1, 2=M2, 3=M3, 4=M4, 5=uniform U, 6=M6 horst)
    int32_t mech_id;
    double uniform_U;
    double facing;
    double W_tot;
    double x0_m;
    double strike_deg;
    double kappa_f;
    double dip_deg;
    double hinge_w;
    double f_hw;
    double g_y;
    double c_y;
    double u_fw;
    double g_fw;
    double lambda_flex;
    double a_roll;
    double L_roll;
    double a_grab;
    double w_grab;

    // Strictly conserved external hydrological inflows (up to 2 catchments)
    int32_t n_inflows;
    int32_t inflow_edge[2];
    double inflow_pos[2];
    double inflow_sigma[2];
    double inflow_A_ext[2];
    double inflow_beta_sed[2];
    double inflow_d_apex[2];

    // Optional snapshot recording (0 = none; >0 = record every record_stride steps + t=0 and t=T)
    int32_t record_stride;

    // 3D Lagrangian advected stratigraphic differential erodibility
    int32_t lith_mode;
    double lith_K_ratio;
    double lith_z_mid;
    double lith_thick;
    double lith_dip_deg;
    double lith_strike_deg;
    double lith_kappa;
    double lith_plunge_y;
    double lith_trans_w;
    double lith_x0_m;
    double lith2_z_offset;
    double lith2_thick;
    double lith2_K_ratio;

    // M6 Asymmetric Fault-Bounded Range
    double range_width_m;
    double range_east_w;
    double range_asym;

    double inflow_p_fan[2];
    double range_east_dstrike_deg;
    double sy_hw;
    double inflow_front_strike_deg;

    // Phase-3 H1
    double mfd_p_chan;
    double A_trans;
    double omega_crit;

    // Phase-3 H2
    int32_t lith_log_blend;
    int32_t cliff_diff_enable;
    double S_cliff;
    double cliff_D_gamma;

    // Phase-3 H3
    double joint_amp;
    double joint_angle_deg;
    double joint_lambda_m;
    int32_t joint_seed;
    double micro_rough_m;

    // Phase-3 H4
    double inflow_L_inf_m;

    // Phase-3 R2
    int32_t range_convex_shoulder;

    // PERM_4A-0 (CP115-B): ABI-safe appended fields
    int32_t strang_split;
    int32_t omp_threads;
};

static_assert(offsetof(SimConfig, range_convex_shoulder) == 720, "Legacy SimConfig ABI shift");
static_assert(offsetof(SimConfig, strang_split) == 724, "SimConfig.strang_split offset mismatch");
static_assert(offsetof(SimConfig, omp_threads) == 728, "SimConfig.omp_threads offset mismatch");
static_assert(sizeof(SimConfig) == 736, "SimConfig LP64 sizeof mismatch");

struct FVConfig {
    int32_t fv_domain_shape;  // 0=rectangle [0,(nx-1)dx]x[0,(ny-1)dy], 1=disk radius R, 2=1D strip
    int32_t fv_mesh_seed;     // deterministic splitmix64 mesh seed
    int32_t fv_lloyd_iters;   // default 2 (clamped 0..5)
    int32_t fv_strang_split;  // 1=FSAL Strang (default), 0=Lie-Trotter
    int32_t fv_n_threads;     // OpenMP threads for diffusion (<=1 -> 1)
    int32_t fv_reserved;      // explicit 8-byte alignment padding (must be 0)
    double  fv_r_min_frac;    // Bridson r_min / h (default 0.80; clamped [0.70, 0.88])
    double  fv_disk_radius_m; // radius R [m] when fv_domain_shape == 1
};

static_assert(offsetof(FVConfig, fv_reserved) == 20, "FVConfig.fv_reserved offset mismatch");
static_assert(offsetof(FVConfig, fv_r_min_frac) == 24, "FVConfig.fv_r_min_frac offset mismatch");
static_assert(offsetof(FVConfig, fv_disk_radius_m) == 32, "FVConfig.fv_disk_radius_m offset mismatch");
static_assert(sizeof(FVConfig) == 40, "FVConfig LP64 sizeof mismatch");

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
    double wall_diff_s;
    double wall_fluvial_s;
    double wall_total_s;
};

static_assert(offsetof(SimDiagnostics, ok) == 96, "Legacy SimDiagnostics ABI shift");
static_assert(offsetof(SimDiagnostics, wall_diff_s) == 104, "SimDiagnostics.wall_diff_s offset mismatch");
static_assert(offsetof(SimDiagnostics, wall_fluvial_s) == 112, "SimDiagnostics.wall_fluvial_s offset mismatch");
static_assert(offsetof(SimDiagnostics, wall_total_s) == 120, "SimDiagnostics.wall_total_s offset mismatch");
static_assert(sizeof(SimDiagnostics) == 128, "SimDiagnostics LP64 sizeof mismatch");

struct FVDiagnostics {
    int32_t n_nodes;
    int32_t n_boundary_nodes;
    int32_t n_tris;
    int32_t n_undirected_edges;
    int32_t n_neg_L_edges;
    int32_t n_obtuse_outside;
    int32_t n_missed_pixels;
    int32_t euler_chi;
    double  area_exact_m2;
    double  area_sum_m2;
    double  area_rel_err;
    double  min_d_ij_m;
    double  max_L_asym_m;
    double  dual_azim_ratio_045;
    double  wall_mesh_s;
    double  wall_proj_s;
};

static_assert(offsetof(FVDiagnostics, euler_chi) == 28, "FVDiagnostics.euler_chi offset mismatch");
static_assert(offsetof(FVDiagnostics, area_exact_m2) == 32, "FVDiagnostics.area_exact_m2 offset mismatch");
static_assert(offsetof(FVDiagnostics, wall_proj_s) == 88, "FVDiagnostics.wall_proj_s offset mismatch");
static_assert(sizeof(FVDiagnostics) == 96, "FVDiagnostics LP64 sizeof mismatch");

}  // extern "C"

namespace {

constexpr double kPi = 3.14159265358979323846;
constexpr int kOmpBlocks = 256;

// ============================================================================
// 1. Core Math Primitives & Portable SplitMix64 (verbatim from space_lem.cpp)
// ============================================================================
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
        const double ratio = b / diff;
        const double term = ratio * std::exp(-H0 / H_star) * (-std::expm1(-gamma));
        return std::max(0.0, H0 + diff * dt + H_star * std::log1p(std::max(0.0, term)));
    } else {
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
        const double om_a2 = 1.0 - alpha * alpha;
        const double inv_a2 = 1.0 / om_a2;
        const double q_cap = D0 * s_cap * inv_a2;
        const double dq_cap = D0 * (1.0 + alpha * alpha) * (inv_a2 * inv_a2);
        const double q_mag = q_cap + dq_cap * (s_mag - s_cap);
        q_out = (s_par / s_mag) * q_mag;
        dq_ds_out = dq_cap;
    }
}

static inline uint64_t splitmix64_next(uint64_t& state) {
    uint64_t z = (state += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

static inline double splitmix64_u01(uint64_t& state) {
    return (splitmix64_next(state) >> 11) * (1.0 / 9007199254740992.0);
}

static inline double splitmix64_normal(uint64_t& state) {
    const double u1 = std::max(1e-12, splitmix64_u01(state));
    const double u2 = splitmix64_u01(state);
    return std::sqrt(-2.0 * std::log(u1)) * std::cos(2.0 * kPi * u2);
}

struct HeapNode {
    double z;
    int32_t idx;
};

struct MinHeap {
    std::vector<HeapNode> data;
    void clear() { data.clear(); }
    void reserve(size_t n) { data.reserve(n); }
    bool empty() const { return data.empty(); }

    void push(double z, int32_t idx) {
        data.push_back({z, idx});
        size_t i = data.size() - 1;
        while (i > 0) {
            const size_t p = (i - 1) >> 1;
            if (data[p].z < data[i].z || (data[p].z == data[i].z && data[p].idx < data[i].idx)) {
                break;
            }
            std::swap(data[p], data[i]);
            i = p;
        }
    }

    HeapNode pop() {
        const HeapNode top = data[0];
        const HeapNode last = data.back();
        data.pop_back();
        if (!data.empty()) {
            size_t i = 0;
            const size_t n = data.size();
            data[0] = last;
            while (true) {
                const size_t l = (i << 1) + 1;
                if (l >= n) break;
                const size_t r = l + 1;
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

// ============================================================================
// 2. Exact Shewchuk Adaptive Geometric Predicates (Zero Heap Alloc, -fno-fast-math)
// ============================================================================
static inline void two_sum(double a, double b, double& x, double& y) {
    x = a + b;
    const double bvirt = x - a;
    const double avirt = x - bvirt;
    const double bround = b - bvirt;
    const double around = a - avirt;
    y = around + bround;
}

static inline void two_diff(double a, double b, double& x, double& y) {
    x = a - b;
    const double bvirt = a - x;
    const double avirt = x + bvirt;
    const double bround = bvirt - b;
    const double around = a - avirt;
    y = around + bround;
}

static inline void two_prod(double a, double b, double& x, double& y) {
    x = a * b;
    y = std::fma(a, b, -x);
}

static inline void two_one_diff(double a1, double a0, double b, double& x2, double& x1, double& x0) {
    double i0 = 0.0;
    two_diff(a0, b, i0, x0);
    two_sum(a1, i0, x2, x1);
}

static inline void two_two_diff(double a1, double a0, double b1, double b0,
                                double& x3, double& x2, double& x1, double& x0) {
    double j1 = 0.0, j0 = 0.0, i0 = 0.0;
    two_one_diff(a1, a0, b0, j1, j0, x0);
    two_one_diff(j1, j0, b1, x3, x2, i0);
    x1 = i0;
}

static int fast_expansion_sum_zeroelim(int elen, const double* e, int flen, const double* f, double* h) {
    double Q = 0.0, Qnew = 0.0, hh = 0.0;
    int eindex = 0, findex = 0, hindex = 0;
    double enow = (elen > 0) ? e[0] : 0.0;
    double fnow = (flen > 0) ? f[0] : 0.0;
    if (elen == 0) {
        for (int i = 0; i < flen; ++i) h[i] = f[i];
        return flen;
    }
    if (flen == 0) {
        for (int i = 0; i < elen; ++i) h[i] = e[i];
        return elen;
    }
    if ((fnow > enow) == (fnow > -enow)) {
        Q = enow;
        enow = (++eindex < elen) ? e[eindex] : 0.0;
    } else {
        Q = fnow;
        fnow = (++findex < flen) ? f[findex] : 0.0;
    }
    if ((eindex < elen) && (findex < flen)) {
        if ((fnow > enow) == (fnow > -enow)) {
            two_sum(enow, Q, Qnew, hh);
            enow = (++eindex < elen) ? e[eindex] : 0.0;
        } else {
            two_sum(fnow, Q, Qnew, hh);
            fnow = (++findex < flen) ? f[findex] : 0.0;
        }
        Q = Qnew;
        if (hh != 0.0) h[hindex++] = hh;
        while ((eindex < elen) && (findex < flen)) {
            if ((fnow > enow) == (fnow > -enow)) {
                two_sum(Q, enow, Qnew, hh);
                enow = (++eindex < elen) ? e[eindex] : 0.0;
            } else {
                two_sum(Q, fnow, Qnew, hh);
                fnow = (++findex < flen) ? f[findex] : 0.0;
            }
            Q = Qnew;
            if (hh != 0.0) h[hindex++] = hh;
        }
    }
    while (eindex < elen) {
        two_sum(Q, enow, Qnew, hh);
        enow = (++eindex < elen) ? e[eindex] : 0.0;
        Q = Qnew;
        if (hh != 0.0) h[hindex++] = hh;
    }
    while (findex < flen) {
        two_sum(Q, fnow, Qnew, hh);
        fnow = (++findex < flen) ? f[findex] : 0.0;
        Q = Qnew;
        if (hh != 0.0) h[hindex++] = hh;
    }
    if ((Q != 0.0) || (hindex == 0)) h[hindex++] = Q;
    return hindex;
}

static int scale_expansion_zeroelim(int elen, const double* e, double b, double* h) {
    if (elen == 0 || b == 0.0) {
        h[0] = 0.0;
        return 1;
    }
    double Q = 0.0, sum = 0.0, hh = 0.0, prod1 = 0.0, prod0 = 0.0;
    int hindex = 0;
    two_prod(e[0], b, Q, hh);
    if (hh != 0.0) h[hindex++] = hh;
    for (int i = 1; i < elen; ++i) {
        two_prod(e[i], b, prod1, prod0);
        two_sum(Q, prod0, sum, hh);
        if (hh != 0.0) h[hindex++] = hh;
        two_sum(prod1, sum, Q, hh);
        if (hh != 0.0) h[hindex++] = hh;
    }
    if ((Q != 0.0) || (hindex == 0)) h[hindex++] = Q;
    return hindex;
}

static double orient2d_exact(double ax, double ay, double bx, double by, double cx, double cy) {
    double p1 = 0.0, p0 = 0.0, q1 = 0.0, q0 = 0.0;
    double ab[4], bc[4], ca[4];
    two_prod(ax, by, p1, p0); two_prod(ay, bx, q1, q0);
    two_two_diff(p1, p0, q1, q0, ab[3], ab[2], ab[1], ab[0]);
    two_prod(bx, cy, p1, p0); two_prod(by, cx, q1, q0);
    two_two_diff(p1, p0, q1, q0, bc[3], bc[2], bc[1], bc[0]);
    two_prod(cx, ay, p1, p0); two_prod(cy, ax, q1, q0);
    two_two_diff(p1, p0, q1, q0, ca[3], ca[2], ca[1], ca[0]);

    double abbc[8], res[12];
    const int n1 = fast_expansion_sum_zeroelim(4, ab, 4, bc, abbc);
    const int n2 = fast_expansion_sum_zeroelim(n1, abbc, 4, ca, res);
    return res[n2 - 1];
}

static inline double orient2d(double ax, double ay, double bx, double by, double cx, double cy) {
    const double detleft = (ax - cx) * (by - cy);
    const double detright = (ay - cy) * (bx - cx);
    const double det = detleft - detright;
    const double detsum = std::abs(detleft) + std::abs(detright);
    if (std::abs(det) > 3.3306690738754716e-16 * detsum) {
        return det;
    }
    return orient2d_exact(ax, ay, bx, by, cx, cy);
}

static double incircle_exact(double ax, double ay, double bx, double by,
                             double cx, double cy, double dx, double dy) {
    double p1 = 0.0, p0 = 0.0, q1 = 0.0, q0 = 0.0;
    double ab[4], bc[4], cd[4], da[4], ac[4], bd[4];
    two_prod(ax, by, p1, p0); two_prod(bx, ay, q1, q0);
    two_two_diff(p1, p0, q1, q0, ab[3], ab[2], ab[1], ab[0]);
    two_prod(bx, cy, p1, p0); two_prod(cx, by, q1, q0);
    two_two_diff(p1, p0, q1, q0, bc[3], bc[2], bc[1], bc[0]);
    two_prod(cx, dy, p1, p0); two_prod(dx, cy, q1, q0);
    two_two_diff(p1, p0, q1, q0, cd[3], cd[2], cd[1], cd[0]);
    two_prod(dx, ay, p1, p0); two_prod(ax, dy, q1, q0);
    two_two_diff(p1, p0, q1, q0, da[3], da[2], da[1], da[0]);
    two_prod(ax, cy, p1, p0); two_prod(cx, ay, q1, q0);
    two_two_diff(p1, p0, q1, q0, ac[3], ac[2], ac[1], ac[0]);
    two_prod(bx, dy, p1, p0); two_prod(dx, by, q1, q0);
    two_two_diff(p1, p0, q1, q0, bd[3], bd[2], bd[1], bd[0]);

    double neg_ac[4], neg_bd[4];
    for (int i = 0; i < 4; ++i) { neg_ac[i] = -ac[i]; neg_bd[i] = -bd[i]; }

    // det(b,c,d) = bc + cd - bd;  det(a,c,d) = ac + cd + da;
    // det(a,b,d) = ab + bd + da;  det(a,b,c) = ab + bc - ac;
    // incircle = (ax^2+ay^2)*det(b,c,d) - (bx^2+by^2)*det(a,c,d)
    //          + (cx^2+cy^2)*det(a,b,d) - (dx^2+dy^2)*det(a,b,c)
    double t8[8];
    double bcd[12], cda[12], dab[12], abc[12];
    int n = fast_expansion_sum_zeroelim(4, bc, 4, cd, t8);
    const int nbcd = fast_expansion_sum_zeroelim(n, t8, 4, neg_bd, bcd);

    n = fast_expansion_sum_zeroelim(4, ac, 4, cd, t8);
    const int ncda = fast_expansion_sum_zeroelim(n, t8, 4, da, cda);
    for (int i = 0; i < ncda; ++i) cda[i] = -cda[i];

    n = fast_expansion_sum_zeroelim(4, ab, 4, bd, t8);
    const int ndab = fast_expansion_sum_zeroelim(n, t8, 4, da, dab);

    n = fast_expansion_sum_zeroelim(4, ab, 4, bc, t8);
    const int nabc = fast_expansion_sum_zeroelim(n, t8, 4, neg_ac, abc);
    for (int i = 0; i < nabc; ++i) abc[i] = -abc[i];

    auto lift_mul = [](int elen, const double* e, double vx, double vy, double* out) -> int {
        double tmp1[24], x2[48], tmp2[24], y2[48];
        const int n1 = scale_expansion_zeroelim(elen, e, vx, tmp1);
        const int nx = scale_expansion_zeroelim(n1, tmp1, vx, x2);
        const int n2 = scale_expansion_zeroelim(elen, e, vy, tmp2);
        const int ny = scale_expansion_zeroelim(n2, tmp2, vy, y2);
        return fast_expansion_sum_zeroelim(nx, x2, ny, y2, out);
    };

    double ta[96], tb[96], tc[96], td[96];
    const int na = lift_mul(nbcd, bcd, ax, ay, ta);
    const int nb = lift_mul(ncda, cda, bx, by, tb);
    const int nc = lift_mul(ndab, dab, cx, cy, tc);
    const int nd = lift_mul(nabc, abc, dx, dy, td);

    double tab[192], tcd[192], tot[384];
    const int nab = fast_expansion_sum_zeroelim(na, ta, nb, tb, tab);
    const int ncd = fast_expansion_sum_zeroelim(nc, tc, nd, td, tcd);
    const int ntot = fast_expansion_sum_zeroelim(nab, tab, ncd, tcd, tot);
    return tot[ntot - 1];
}

static inline double incircle(double ax, double ay, double bx, double by,
                              double cx, double cy, double dx, double dy) {
    const double adx = ax - dx, ady = ay - dy;
    const double bdx = bx - dx, bdy = by - dy;
    const double cdx = cx - dx, cdy = cy - dy;

    const double bdxcdy = bdx * cdy, cdxbdy = cdx * bdy;
    const double alift = adx * adx + ady * ady;
    const double cdxady = cdx * ady, adxcdy = adx * cdy;
    const double blift = bdx * bdx + bdy * bdy;
    const double adxbdy = adx * bdy, bdxady = bdx * ady;
    const double clift = cdx * cdx + cdy * cdy;

    const double det = alift * (bdxcdy - cdxbdy)
                     + blift * (cdxady - adxcdy)
                     + clift * (adxbdy - bdxady);
    const double permanent = (std::abs(bdxcdy) + std::abs(cdxbdy)) * alift
                           + (std::abs(cdxady) + std::abs(adxcdy)) * blift
                           + (std::abs(adxbdy) + std::abs(bdxady)) * clift;
    if (std::abs(det) > 1.1102230246251565e-15 * permanent) {
        return det;
    }
    return incircle_exact(ax, ay, bx, by, cx, cy, dx, dy);
}

// ============================================================================
// 3. Morton-Sorted Walking Bowyer-Watson Delaunay Triangulation (O(N log N))
// ============================================================================
struct DelaunayTri {
    int32_t v[3];
    int32_t adj[3];
    uint8_t alive;
};

static inline uint32_t part1by1(uint32_t x) {
    x &= 0x0000ffffU;
    x = (x | (x << 8)) & 0x00ff00ffU;
    x = (x | (x << 4)) & 0x0f0f0f0fU;
    x = (x | (x << 2)) & 0x33333333U;
    x = (x | (x << 1)) & 0x55555555U;
    return x;
}

static bool build_delaunay_bw(const std::vector<double>& px, const std::vector<double>& py,
                              std::vector<std::array<int32_t, 3>>& out_tris) {
    const int32_t N = static_cast<int32_t>(px.size());
    if (N < 3) return false;

    double xmin = px[0], xmax = px[0], ymin = py[0], ymax = py[0];
    for (int32_t i = 1; i < N; ++i) {
        if (px[i] < xmin) xmin = px[i];
        if (px[i] > xmax) xmax = px[i];
        if (py[i] < ymin) ymin = py[i];
        if (py[i] > ymax) ymax = py[i];
    }
    const double span_x = std::max(1e-9, xmax - xmin);
    const double span_y = std::max(1e-9, ymax - ymin);
    const double S = std::max(span_x, span_y);
    const double cx = 0.5 * (xmin + xmax);
    const double cy = 0.5 * (ymin + ymax);

    // 32-bit Morton Z-order sort
    std::vector<uint32_t> mkey(N);
    std::vector<int32_t> order(N);
    const double sx_q = 65535.0 / span_x;
    const double sy_q = 65535.0 / span_y;
    for (int32_t i = 0; i < N; ++i) {
        const uint32_t qx = static_cast<uint32_t>(std::clamp((px[i] - xmin) * sx_q, 0.0, 65535.0));
        const uint32_t qy = static_cast<uint32_t>(std::clamp((py[i] - ymin) * sy_q, 0.0, 65535.0));
        mkey[i] = (part1by1(qy) << 1) | part1by1(qx);
        order[i] = i;
    }
    std::sort(order.begin(), order.end(), [&](int32_t a, int32_t b) {
        if (mkey[a] != mkey[b]) return mkey[a] < mkey[b];
        return a < b;
    });

    // Append 3 asymmetric super-vertices
    std::vector<double> ax(N + 3), ay(N + 3);
    std::memcpy(ax.data(), px.data(), sizeof(double) * static_cast<size_t>(N));
    std::memcpy(ay.data(), py.data(), sizeof(double) * static_cast<size_t>(N));
    ax[N]     = cx - 100.3 * S; ay[N]     = cy - 50.7 * S;
    ax[N + 1] = cx + 100.9 * S; ay[N + 1] = cy - 50.1 * S;
    ax[N + 2] = cx + 0.13 * S;  ay[N + 2] = cy + 120.7 * S;

    std::vector<DelaunayTri> tris;
    tris.reserve(static_cast<size_t>(2 * N + 64));
    tris.push_back({{N, N + 1, N + 2}, {-1, -1, -1}, 1});

    std::vector<int32_t> free_tris;
    free_tris.reserve(64);
    std::vector<uint32_t> cav_stamp(1, 0);
    cav_stamp.reserve(static_cast<size_t>(2 * N + 64));
    uint32_t stamp = 0;

    std::vector<int32_t> next_edge(static_cast<size_t>(N + 3), -1);
    std::vector<int32_t> cav_list;
    cav_list.reserve(32);
    struct CavEdge {
        int32_t u1;
        int32_t u2;
        int32_t nb;
        int32_t nb_slot;
    };
    std::vector<CavEdge> bnd_edges, ring;
    bnd_edges.reserve(32);
    ring.reserve(32);
    std::vector<int32_t> new_tris;
    new_tris.reserve(32);

    int32_t last_tri = 0;

    for (int32_t ord_i = 0; ord_i < N; ++ord_i) {
        const int32_t pid = order[ord_i];
        const double x_p = ax[pid];
        const double y_p = ay[pid];

        // 1. Visibility walk from last_tri
        int32_t cur = last_tri;
        if (cur < 0 || cur >= static_cast<int32_t>(tris.size()) || !tris[cur].alive) {
            cur = -1;
            for (int32_t t = 0; t < static_cast<int32_t>(tris.size()); ++t) {
                if (tris[t].alive) { cur = t; break; }
            }
            if (cur < 0) return false;
        }

        bool found = false;
        for (int hops = 0; hops < 4096; ++hops) {
            const DelaunayTri& T = tris[cur];
            bool stepped = false;
            const int e0 = hops % 3;
            for (int k = 0; k < 3; ++k) {
                const int e = (e0 + k) % 3;
                const int32_t u1 = T.v[(e + 1) % 3];
                const int32_t u2 = T.v[(e + 2) % 3];
                if (orient2d(ax[u1], ay[u1], ax[u2], ay[u2], x_p, y_p) < 0.0) {
                    const int32_t nxt = T.adj[e];
                    if (nxt >= 0) {
                        cur = nxt;
                        stepped = true;
                        break;
                    }
                }
            }
            if (!stepped) {
                // Verify all 3 edges >= 0
                if (orient2d(ax[T.v[1]], ay[T.v[1]], ax[T.v[2]], ay[T.v[2]], x_p, y_p) >= 0.0 &&
                    orient2d(ax[T.v[2]], ay[T.v[2]], ax[T.v[0]], ay[T.v[0]], x_p, y_p) >= 0.0 &&
                    orient2d(ax[T.v[0]], ay[T.v[0]], ax[T.v[1]], ay[T.v[1]], x_p, y_p) >= 0.0) {
                    found = true;
                }
                break;
            }
        }
        if (!found) {
            cur = -1;
            for (int32_t t = 0; t < static_cast<int32_t>(tris.size()); ++t) {
                if (!tris[t].alive) continue;
                const DelaunayTri& T = tris[t];
                if (orient2d(ax[T.v[1]], ay[T.v[1]], ax[T.v[2]], ay[T.v[2]], x_p, y_p) >= 0.0 &&
                    orient2d(ax[T.v[2]], ay[T.v[2]], ax[T.v[0]], ay[T.v[0]], x_p, y_p) >= 0.0 &&
                    orient2d(ax[T.v[0]], ay[T.v[0]], ax[T.v[1]], ay[T.v[1]], x_p, y_p) >= 0.0) {
                    cur = t;
                    found = true;
                    break;
                }
            }
            if (!found) return false;
        }

        // 2. Local BFS cavity flood
        ++stamp;
        if (stamp == 0) {
            std::fill(cav_stamp.begin(), cav_stamp.end(), 0);
            stamp = 1;
        }
        cav_list.clear();
        cav_stamp[cur] = stamp;
        cav_list.push_back(cur);

        // Edge-landing guard: if point lands strictly on edge of cur, include twin
        for (int e = 0; e < 3; ++e) {
            const int32_t u1 = tris[cur].v[(e + 1) % 3];
            const int32_t u2 = tris[cur].v[(e + 2) % 3];
            if (orient2d(ax[u1], ay[u1], ax[u2], ay[u2], x_p, y_p) == 0.0) {
                const int32_t nb = tris[cur].adj[e];
                if (nb >= 0 && cav_stamp[nb] != stamp) {
                    cav_stamp[nb] = stamp;
                    cav_list.push_back(nb);
                }
            }
        }

        for (size_t q = 0; q < cav_list.size(); ++q) {
            const int32_t t = cav_list[q];
            for (int e = 0; e < 3; ++e) {
                const int32_t nb = tris[t].adj[e];
                if (nb < 0 || cav_stamp[nb] == stamp) continue;
                const DelaunayTri& Ntri = tris[nb];
                if (incircle(ax[Ntri.v[0]], ay[Ntri.v[0]],
                             ax[Ntri.v[1]], ay[Ntri.v[1]],
                             ax[Ntri.v[2]], ay[Ntri.v[2]], x_p, y_p) > 0.0) {
                    cav_stamp[nb] = stamp;
                    cav_list.push_back(nb);
                }
            }
        }

        // 3. Extract cavity boundary edges AND record nb_slot BEFORE freeing (zero-aliasing fix!)
        bnd_edges.clear();
        for (int32_t t : cav_list) {
            const DelaunayTri& T = tris[t];
            for (int e = 0; e < 3; ++e) {
                const int32_t nb = T.adj[e];
                if (nb < 0 || cav_stamp[nb] != stamp) {
                    int32_t nb_slot = -1;
                    if (nb >= 0) {
                        const DelaunayTri& Ntri = tris[nb];
                        for (int s = 0; s < 3; ++s) {
                            if (Ntri.adj[s] == t) { nb_slot = s; break; }
                        }
                        if (nb_slot < 0) return false;
                    }
                    bnd_edges.push_back({T.v[(e + 1) % 3], T.v[(e + 2) % 3], nb, nb_slot});
                }
            }
        }

        const size_t k_ring = bnd_edges.size();
        if (k_ring < 3) return false;
        for (size_t i = 0; i < k_ring; ++i) {
            next_edge[bnd_edges[i].u1] = static_cast<int32_t>(i);
        }
        ring.clear();
        int32_t idx = 0;
        for (size_t i = 0; i < k_ring; ++i) {
            ring.push_back(bnd_edges[idx]);
            idx = next_edge[bnd_edges[idx].u2];
            if (idx < 0) {
                for (size_t j = 0; j < k_ring; ++j) next_edge[bnd_edges[j].u1] = -1;
                return false;
            }
        }
        for (size_t i = 0; i < k_ring; ++i) next_edge[bnd_edges[i].u1] = -1;
        if (ring.size() != k_ring) return false;

        // 4. Mark cavity dead and push to free_tris
        for (int32_t t : cav_list) {
            tris[t].alive = 0;
            free_tris.push_back(t);
        }

        // 5. Allocate k_ring fan triangles & stitch O(1) twins
        new_tris.resize(k_ring);
        for (size_t i = 0; i < k_ring; ++i) {
            int32_t nt = -1;
            if (!free_tris.empty()) {
                nt = free_tris.back();
                free_tris.pop_back();
            } else {
                nt = static_cast<int32_t>(tris.size());
                tris.push_back({{0, 0, 0}, {-1, -1, -1}, 0});
                cav_stamp.push_back(0);
            }
            new_tris[i] = nt;
        }
        for (size_t i = 0; i < k_ring; ++i) {
            const int32_t nt = new_tris[i];
            const CavEdge& ce = ring[i];
            DelaunayTri& T = tris[nt];
            T.v[0] = ce.u1;
            T.v[1] = ce.u2;
            T.v[2] = pid;
            T.adj[0] = new_tris[(i + 1) % k_ring];
            T.adj[1] = new_tris[(i + k_ring - 1) % k_ring];
            T.adj[2] = ce.nb;
            T.alive = 1;
            if (ce.nb >= 0) {
                tris[ce.nb].adj[ce.nb_slot] = nt;
            }
        }
        last_tri = new_tris[0];
    }

    // 6. Strip super-triangles & check CCW orientation
    out_tris.clear();
    out_tris.reserve(tris.size());
    for (const DelaunayTri& T : tris) {
        if (!T.alive) continue;
        if (T.v[0] >= N || T.v[1] >= N || T.v[2] >= N) continue;
        if (orient2d(px[T.v[0]], py[T.v[0]], px[T.v[1]], py[T.v[1]], px[T.v[2]], py[T.v[2]]) <= 0.0) {
            return false;
        }
        out_tris.push_back({T.v[0], T.v[1], T.v[2]});
    }
    return !out_tris.empty();
}

// ============================================================================
// 4. Exact Clipped Voronoi Dual Geometry (Half-Plane + Circular Arc) & Bridson
// ============================================================================
struct DomainSpec {
    int32_t shape;    // 0=rect, 1=disk, 2=strip
    double Lx;        // shape 0, 2
    double Ly;        // shape 0, 2 (W for strip)
    double R;         // shape 1
    double h;         // target spacing
    double area_exact;
};

static inline bool point_in_domain(const DomainSpec& dom, double x, double y, double tol = 1e-9) {
    if (dom.shape == 1) {
        return (x * x + y * y) <= (dom.R + tol) * (dom.R + tol);
    }
    return (x >= -tol && x <= dom.Lx + tol && y >= -tol && y <= dom.Ly + tol);
}

struct VoronoiCellOut {
    double area;
    double cx;
    double cy;
    int32_t n_edges;
    int32_t nbr[48];
    double L[48];
};

static bool compute_clipped_voronoi_cell(int32_t i,
                                         const std::vector<double>& px,
                                         const std::vector<double>& py,
                                         const std::vector<int32_t>& del_nbrs,
                                         const DomainSpec& dom,
                                         VoronoiCellOut& out) {
    const double xi = px[i];
    const double yi = py[i];

    // Sort Delaunay neighbors by squared distance ascending for fast, tight clipping
    struct NbrD { int32_t j; double d2; };
    NbrD sorted_nb[64];
    int n_nb = 0;
    double max_d2 = dom.h * dom.h;
    for (int32_t j : del_nbrs) {
        if (n_nb >= 64) break;
        const double dx = px[j] - xi;
        const double dy = py[j] - yi;
        const double d2 = dx * dx + dy * dy;
        if (d2 > max_d2) max_d2 = d2;
        sorted_nb[n_nb++] = {j, d2};
    }
    std::sort(sorted_nb, sorted_nb + n_nb, [](const NbrD& a, const NbrD& b) {
        if (a.d2 != b.d2) return a.d2 < b.d2;
        return a.j < b.j;
    });

    const double pad = std::max(2.5 * std::sqrt(max_d2), 3.0 * dom.h);
    double u0 = 0.0, u1 = 0.0, v0 = 0.0, v1 = 0.0;
    if (dom.shape == 1) {
        u0 = std::max(-dom.R, xi - pad) - xi;
        u1 = std::min( dom.R, xi + pad) - xi;
        v0 = std::max(-dom.R, yi - pad) - yi;
        v1 = std::min( dom.R, yi + pad) - yi;
    } else {
        u0 = std::max(0.0, xi - pad) - xi;
        u1 = std::min(dom.Lx, xi + pad) - xi;
        v0 = std::max(0.0, yi - pad) - yi;
        v1 = std::min(dom.Ly, yi + pad) - yi;
    }

    constexpr int kMaxV = 64;
    double pu[kMaxV], pv[kMaxV], nu[kMaxV], nv[kMaxV];
    int32_t pt[kMaxV], nt[kMaxV];
    int m = 4;
    pu[0] = u0; pv[0] = v0; pt[0] = -1;
    pu[1] = u1; pv[1] = v0; pt[1] = -1;
    pu[2] = u1; pv[2] = v1; pt[2] = -1;
    pu[3] = u0; pv[3] = v1; pt[3] = -1;

    // Sutherland-Hodgman half-plane clipping against every Delaunay neighbor bisector
    for (int idx_n = 0; idx_n < n_nb; ++idx_n) {
        const int32_t j = sorted_nb[idx_n].j;
        const double dx = px[j] - xi;
        const double dy = py[j] - yi;
        const double rhs = 0.5 * sorted_nb[idx_n].d2;

        double vals[kMaxV];
        bool any_out = false, any_in = false;
        for (int k = 0; k < m; ++k) {
            vals[k] = dx * pu[k] + dy * pv[k] - rhs;
            if (vals[k] > 0.0) any_out = true;
            else any_in = true;
        }
        if (!any_out) continue;
        if (!any_in) return false;

        int nm = 0;
        for (int k = 0; k < m; ++k) {
            const int kn = (k + 1 == m) ? 0 : (k + 1);
            const double sa = vals[k];
            const double sb = vals[kn];
            const bool inA = (sa <= 0.0);
            const bool inB = (sb <= 0.0);
            if (inA && inB) {
                if (nm < kMaxV) { nu[nm] = pu[k]; nv[nm] = pv[k]; nt[nm] = pt[k]; ++nm; }
            } else if (inA && !inB) {
                if (nm < kMaxV) { nu[nm] = pu[k]; nv[nm] = pv[k]; nt[nm] = pt[k]; ++nm; }
                const double t = sa / (sa - sb);
                if (nm < kMaxV) {
                    nu[nm] = pu[k] + t * (pu[kn] - pu[k]);
                    nv[nm] = pv[k] + t * (pv[kn] - pv[k]);
                    nt[nm] = j;
                    ++nm;
                }
            } else if (!inA && inB) {
                const double t = sa / (sa - sb);
                if (nm < kMaxV) {
                    nu[nm] = pu[k] + t * (pu[kn] - pu[k]);
                    nv[nm] = pv[k] + t * (pv[kn] - pv[k]);
                    nt[nm] = pt[k];
                    ++nm;
                }
            }
        }
        // Compact out zero-length edges while preserving surviving edge tags
        m = 0;
        for (int k = 0; k < nm; ++k) {
            const int kn = (k + 1 == nm) ? 0 : (k + 1);
            const double dlen = std::hypot(nu[kn] - nu[k], nv[kn] - nv[k]);
            if (dlen > 1e-13) {
                pu[m] = nu[k];
                pv[m] = nv[k];
                pt[m] = nt[k];
                ++m;
            }
        }
        if (m < 3) return false;
    }

    out.n_edges = 0;
    if (dom.shape != 1) {
        // Exact shoelace in local shifted coordinates
        double twoA = 0.0, cx_acc = 0.0, cy_acc = 0.0;
        for (int k = 0; k < m; ++k) {
            const int kn = (k + 1 == m) ? 0 : (k + 1);
            const double cr = pu[k] * pv[kn] - pu[kn] * pv[k];
            twoA += cr;
            cx_acc += (pu[k] + pu[kn]) * cr;
            cy_acc += (pv[k] + pv[kn]) * cr;
            if (pt[k] >= 0) {
                const double elen = std::hypot(pu[kn] - pu[k], pv[kn] - pv[k]);
                if (elen > 0.0 && out.n_edges < 48) {
                    out.nbr[out.n_edges] = pt[k];
                    out.L[out.n_edges] = elen;
                    ++out.n_edges;
                }
            }
        }
        if (twoA <= 1e-15) return false;
        out.area = 0.5 * twoA;
        out.cx = xi + cx_acc / (3.0 * twoA);
        out.cy = yi + cy_acc / (3.0 * twoA);
        return true;
    }

    // Exact circular disk clipping: intersect convex polygon edges with X^2 + Y^2 <= R^2
    struct Seg { double ax, ay, bx, by; int32_t tag; };
    Seg segs[kMaxV];
    int n_seg = 0;
    const double R = dom.R;
    const double R2 = R * R;

    for (int k = 0; k < m; ++k) {
        const int kn = (k + 1 == m) ? 0 : (k + 1);
        const double ax = xi + pu[k], ay = yi + pv[k];
        const double bx = xi + pu[kn], by = yi + pv[kn];
        const double dx = bx - ax, dy = by - ay;
        const double a = dx * dx + dy * dy;
        if (a <= 1e-26) continue;
        const double b = 2.0 * (ax * dx + ay * dy);
        const double c = ax * ax + ay * ay - R2;
        const double disc = b * b - 4.0 * a * c;
        if (disc <= 0.0) continue;
        const double sq = std::sqrt(disc);
        const double t1 = (-b - sq) / (2.0 * a);
        const double t2 = (-b + sq) / (2.0 * a);
        const double ta = std::max(0.0, t1);
        const double tb = std::min(1.0, t2);
        if (tb > ta + 1e-14 && n_seg < kMaxV) {
            segs[n_seg++] = {ax + ta * dx, ay + ta * dy, ax + tb * dx, ay + tb * dy, pt[k]};
        }
    }
    if (n_seg == 0) return false;

    double area = 0.0, Mx = 0.0, My = 0.0;
    const double R3_3 = (R * R * R) / 3.0;
    for (int s = 0; s < n_seg; ++s) {
        const Seg& sg = segs[s];
        const double cr = sg.ax * sg.by - sg.ay * sg.bx;
        area += 0.5 * cr;
        Mx += (cr / 6.0) * (sg.ax + sg.bx);
        My += (cr / 6.0) * (sg.ay + sg.by);
        if (sg.tag >= 0 && out.n_edges < 48) {
            const double elen = std::hypot(sg.bx - sg.ax, sg.by - sg.ay);
            if (elen > 0.0) {
                out.nbr[out.n_edges] = sg.tag;
                out.L[out.n_edges] = elen;
                ++out.n_edges;
            }
        }
        const Seg& nxt = segs[(s + 1 == n_seg) ? 0 : (s + 1)];
        const double gap = std::hypot(nxt.ax - sg.bx, nxt.ay - sg.by);
        if (gap > 1e-11) {
            const double th1 = std::atan2(sg.by, sg.bx);
            const double th2 = std::atan2(nxt.ay, nxt.ax);
            double dth = th2 - th1;
            if (dth <= 0.0) dth += 2.0 * kPi;
            area += 0.5 * R2 * dth;
            Mx += R3_3 * (std::sin(th2) - std::sin(th1));
            My += R3_3 * (std::cos(th1) - std::cos(th2));
        }
    }
    if (area <= 1e-15) return false;
    out.area = area;
    out.cx = Mx / area;
    out.cy = My / area;
    return true;
}

static bool generate_bridson_points(const SimConfig& cfg, const FVConfig& fv,
                                    const DomainSpec& dom,
                                    std::vector<double>& px,
                                    std::vector<double>& py,
                                    std::vector<uint8_t>& pinned,
                                    std::vector<uint8_t>& is_outlet,
                                    int32_t& out_n_bnd) {
    const double r_min_frac = (fv.fv_r_min_frac > 0.0) ? std::clamp(fv.fv_r_min_frac, 0.70, 0.88) : 0.80;
    const double r_min = r_min_frac * dom.h;
    const double r_min2 = r_min * r_min;
    const double cell_sz = r_min / std::sqrt(2.0);
    const double inv_cell = 1.0 / cell_sz;

    uint64_t st = static_cast<uint64_t>(static_cast<uint32_t>(fv.fv_mesh_seed)) ^ 0x9E3779B97F4A7C15ULL;

    double xmin = 0.0, xmax = dom.Lx, ymin = 0.0, ymax = dom.Ly;
    if (dom.shape == 1) {
        xmin = -dom.R; xmax = dom.R;
        ymin = -dom.R; ymax = dom.R;
    }
    const int gnx = std::max(1, static_cast<int>(std::ceil((xmax - xmin) * inv_cell)) + 2);
    const int gny = std::max(1, static_cast<int>(std::ceil((ymax - ymin) * inv_cell)) + 2);
    std::vector<int32_t> cell_head(static_cast<size_t>(gnx) * static_cast<size_t>(gny), -1);
    std::vector<int32_t> pt_next;

    px.clear(); py.clear(); pinned.clear(); is_outlet.clear();
    const size_t est_n = static_cast<size_t>(dom.area_exact / (dom.h * dom.h) * 1.35) + 512;
    px.reserve(est_n); py.reserve(est_n); pinned.reserve(est_n); is_outlet.reserve(est_n);
    pt_next.reserve(est_n);

    auto grid_idx = [&](double x, double y, int& gx, int& gy) {
        gx = std::clamp(static_cast<int>(std::floor((x - xmin) * inv_cell)), 0, gnx - 1);
        gy = std::clamp(static_cast<int>(std::floor((y - ymin) * inv_cell)), 0, gny - 1);
    };

    auto add_point = [&](double x, double y, uint8_t pin, uint8_t out) -> int32_t {
        const int32_t id = static_cast<int32_t>(px.size());
        px.push_back(x);
        py.push_back(y);
        pinned.push_back(pin);
        is_outlet.push_back(out);
        int gx = 0, gy = 0;
        grid_idx(x, y, gx, gy);
        const size_t cidx = static_cast<size_t>(gy) * static_cast<size_t>(gnx) + static_cast<size_t>(gx);
        pt_next.push_back(cell_head[cidx]);
        cell_head[cidx] = id;
        return id;
    };

    auto fits_rmin = [&](double x, double y) -> bool {
        if (dom.shape == 0) {
            if (x <= 1e-9 || x >= dom.Lx - 1e-9 || y <= 1e-9 || y >= dom.Ly - 1e-9) return false;
        } else if (dom.shape == 1) {
            if (x * x + y * y >= (dom.R - 1e-9) * (dom.R - 1e-9)) return false;
        } else {
            const double pad_w = 0.40 * dom.h;
            if (x < r_min || x > dom.Lx - pad_w || y < pad_w || y > dom.Ly - pad_w) return false;
        }
        int gx = 0, gy = 0;
        grid_idx(x, y, gx, gy);
        const int x0 = std::max(0, gx - 2), x1 = std::min(gnx - 1, gx + 2);
        const int y0 = std::max(0, gy - 2), y1 = std::min(gny - 1, gy + 2);
        for (int cy = y0; cy <= y1; ++cy) {
            const size_t row = static_cast<size_t>(cy) * static_cast<size_t>(gnx);
            for (int cx = x0; cx <= x1; ++cx) {
                for (int32_t q = cell_head[row + static_cast<size_t>(cx)]; q >= 0; q = pt_next[q]) {
                    const double dx = px[q] - x;
                    const double dy = py[q] - y;
                    if (dx * dx + dy * dy < r_min2) return false;
                }
            }
        }
        return true;
    };

    // 1. Pre-seed pinned boundary nodes
    if (dom.shape == 0) {
        const int nx = cfg.nx;
        const int ny = cfg.ny;
        auto rect_out = [&](double x, double y) -> uint8_t {
            uint8_t o = 0;
            if ((cfg.outlet_mask & 1) && x <= 1e-9) o = 1;
            if ((cfg.outlet_mask & 2) && x >= dom.Lx - 1e-9) o = 1;
            if ((cfg.outlet_mask & 4) && y <= 1e-9) o = 1;
            if ((cfg.outlet_mask & 8) && y >= dom.Ly - 1e-9) o = 1;
            return o;
        };
        for (int i = 0; i < nx; ++i) add_point(i * cfg.dx, 0.0, 1, rect_out(i * cfg.dx, 0.0));
        for (int j = 1; j < ny; ++j) add_point(dom.Lx, j * cfg.dy, 1, rect_out(dom.Lx, j * cfg.dy));
        for (int i = nx - 2; i >= 0; --i) add_point(i * cfg.dx, dom.Ly, 1, rect_out(i * cfg.dx, dom.Ly));
        for (int j = ny - 2; j >= 1; --j) add_point(0.0, j * cfg.dy, 1, rect_out(0.0, j * cfg.dy));
    } else if (dom.shape == 1) {
        const int M = std::max(16, static_cast<int>(std::llround(2.0 * kPi * dom.R / dom.h)));
        const double th0 = 2.0 * kPi * splitmix64_u01(st);
        const uint8_t o = (cfg.outlet_mask != 0) ? 1 : 0;
        for (int k = 0; k < M; ++k) {
            const double th = th0 + (2.0 * kPi * static_cast<double>(k)) / static_cast<double>(M);
            add_point(dom.R * std::cos(th), dom.R * std::sin(th), 1, o);
        }
    } else {
        // domain_shape == 2: 1D strip, ONLY Dirichlet x == 0 pinned; Neumann walls unpinned!
        const int My = std::max(4, static_cast<int>(std::llround(dom.Ly / dom.h)));
        const double dy_b = dom.Ly / static_cast<double>(My);
        const uint8_t o = (cfg.outlet_mask & 1) ? 1 : 0;
        for (int j = 0; j < My; ++j) {
            add_point(0.0, (static_cast<double>(j) + 0.5) * dy_b, 1, o);
        }
    }
    out_n_bnd = static_cast<int32_t>(px.size());

    // 2. Active-list Bridson Poisson-disk interior fill
    std::vector<int32_t> active;
    active.reserve(est_n);
    for (int32_t b = 0; b < out_n_bnd; ++b) active.push_back(b);

    // Seed interior center
    const double cx0 = (dom.shape == 1) ? 0.0 : (0.5 * dom.Lx);
    const double cy0 = (dom.shape == 1) ? 0.0 : (0.5 * dom.Ly);
    if (fits_rmin(cx0, cy0)) {
        active.push_back(add_point(cx0, cy0, 0, 0));
    }

    constexpr int kTries = 30;
    while (!active.empty()) {
        const size_t aidx = static_cast<size_t>(splitmix64_next(st) % active.size());
        const int32_t base_id = active[aidx];
        const double bx = px[base_id];
        const double by = py[base_id];
        bool placed = false;
        for (int t = 0; t < kTries; ++t) {
            const double r = r_min * std::sqrt(1.0 + 3.0 * splitmix64_u01(st));
            const double ang = 2.0 * kPi * splitmix64_u01(st);
            const double nx_p = bx + r * std::cos(ang);
            const double ny_p = by + r * std::sin(ang);
            if (fits_rmin(nx_p, ny_p)) {
                active.push_back(add_point(nx_p, ny_p, 0, 0));
                placed = true;
                break;
            }
        }
        if (!placed) {
            active[aidx] = active.back();
            active.pop_back();
        }
    }

    // 3. Deterministic maximal gap-fill scan over empty cells
    for (int gy = 0; gy < gny; ++gy) {
        const double y_lo = ymin + static_cast<double>(gy) * cell_sz;
        for (int gx = 0; gx < gnx; ++gx) {
            const size_t cidx = static_cast<size_t>(gy) * static_cast<size_t>(gnx) + static_cast<size_t>(gx);
            if (cell_head[cidx] >= 0) continue;
            const double x_lo = xmin + static_cast<double>(gx) * cell_sz;
            for (int t = 0; t < 8; ++t) {
                const double cand_x = x_lo + cell_sz * splitmix64_u01(st);
                const double cand_y = y_lo + cell_sz * splitmix64_u01(st);
                if (fits_rmin(cand_x, cand_y)) {
                    add_point(cand_x, cand_y, 0, 0);
                    break;
                }
            }
        }
    }
    return px.size() >= 12;
}

// ============================================================================
// 5. FV Mesh, Static CSR, Undirected Edges, WLS Metric & Barycentric Projection
// ============================================================================
struct FVMesh {
    DomainSpec dom{};
    int32_t N = 0;
    int32_t n_bnd = 0;
    int32_t M = 0;       // undirected Voronoi edges
    int32_t n_tris = 0;

    std::vector<double> x, y, A, inv_A;
    std::vector<uint8_t> pinned, is_outlet;
    std::vector<std::array<int32_t, 3>> tris;

    // Directed CSR (sorted by col_idx ascending per row)
    std::vector<int32_t> row_ptr;
    std::vector<int32_t> col_idx;
    std::vector<int32_t> csr_opp;
    std::vector<int32_t> csr_eid;
    std::vector<int8_t>  csr_sign; // -1 if u == edge_u[eid], +1 if u == edge_v[eid]
    std::vector<double>  csr_L;
    std::vector<double>  csr_d;
    std::vector<double>  csr_nx;
    std::vector<double>  csr_ny;

    // Undirected edges (edge_u[e] < edge_v[e])
    std::vector<int32_t> edge_u;
    std::vector<int32_t> edge_v;
    std::vector<double>  edge_L;
    std::vector<double>  edge_d;
    std::vector<double>  edge_nx;
    std::vector<double>  edge_ny;

    // Precomputed 2x2 inverse WLS gradient metric G_u^{-1}
    std::vector<double> g_inv_xx, g_inv_xy, g_inv_yy;

    // Precomputed post-simulation barycentric raster projection table
    int32_t proj_nx = 0, proj_ny = 0;
    std::vector<int32_t> pix_tri;     // >= 0: triangle index; -2: nearest-node Neumann fallback; -1: outside disk
    std::vector<int32_t> pix_node;    // nearest node index if pix_tri == -2
    std::vector<double>  pix_w0, pix_w1, pix_w2;

    FVDiagnostics fv_diag{};
};

static bool build_fv_mesh_and_operators(const SimConfig& cfg, const FVConfig& fv,
                                        bool need_projection, FVMesh& mesh) {
    using SteadyClock = std::chrono::steady_clock;
    const auto t0 = SteadyClock::now();

    std::memset(&mesh.fv_diag, 0, sizeof(mesh.fv_diag));
    const int32_t shape = fv.fv_domain_shape;
    if (shape < 0 || shape > 2) return false;
    if (cfg.nx < 2 || cfg.ny < 2 || cfg.dx <= 0.0 || cfg.dy <= 0.0) return false;

    DomainSpec dom{};
    dom.shape = shape;
    dom.h = std::sqrt(cfg.dx * cfg.dy);
    if (shape == 0 || shape == 2) {
        dom.Lx = static_cast<double>(cfg.nx - 1) * cfg.dx;
        dom.Ly = static_cast<double>(cfg.ny - 1) * cfg.dy;
        dom.R = 0.0;
        dom.area_exact = dom.Lx * dom.Ly;
    } else {
        dom.R = (fv.fv_disk_radius_m > 0.0)
                    ? fv.fv_disk_radius_m
                    : (0.5 * static_cast<double>(std::min(cfg.nx, cfg.ny) - 1) * dom.h);
        if (dom.R <= 2.0 * dom.h) return false;
        dom.Lx = 2.0 * dom.R;
        dom.Ly = 2.0 * dom.R;
        dom.area_exact = kPi * dom.R * dom.R;
    }
    mesh.dom = dom;

    if (!generate_bridson_points(cfg, fv, dom, mesh.x, mesh.y, mesh.pinned, mesh.is_outlet, mesh.n_bnd)) {
        return false;
    }
    const int32_t N = static_cast<int32_t>(mesh.x.size());
    mesh.N = N;

    std::vector<std::vector<int32_t>> del_nbrs(static_cast<size_t>(N));
    auto rebuild_del_nbrs = [&]() -> int64_t {
        for (int32_t i = 0; i < N; ++i) del_nbrs[i].clear();
        for (const auto& t : mesh.tris) {
            del_nbrs[t[0]].push_back(t[1]); del_nbrs[t[0]].push_back(t[2]);
            del_nbrs[t[1]].push_back(t[2]); del_nbrs[t[1]].push_back(t[0]);
            del_nbrs[t[2]].push_back(t[0]); del_nbrs[t[2]].push_back(t[1]);
        }
        int64_t dir_edges = 0;
        for (int32_t i = 0; i < N; ++i) {
            auto& v = del_nbrs[i];
            std::sort(v.begin(), v.end());
            v.erase(std::unique(v.begin(), v.end()), v.end());
            dir_edges += static_cast<int64_t>(v.size());
        }
        return dir_edges / 2;
    };

    // Lloyd relaxation passes (strictly moving pinned[i] == 0 nodes only!)
    const int lloyd_iters = std::clamp(fv.fv_lloyd_iters, 0, 5);
    std::vector<double> new_x(static_cast<size_t>(N)), new_y(static_cast<size_t>(N));
    VoronoiCellOut cell{};
    for (int it = 0; it < lloyd_iters; ++it) {
        if (!build_delaunay_bw(mesh.x, mesh.y, mesh.tris)) return false;
        rebuild_del_nbrs();
        for (int32_t i = 0; i < N; ++i) {
            if (mesh.pinned[i]) {
                new_x[i] = mesh.x[i];
                new_y[i] = mesh.y[i];
                continue;
            }
            if (!compute_clipped_voronoi_cell(i, mesh.x, mesh.y, del_nbrs[i], dom, cell)) {
                return false;
            }
            double cx = cell.cx, cy = cell.cy;
            if (dom.shape == 1) {
                const double r = std::hypot(cx, cy);
                if (r >= dom.R - 1e-6) {
                    const double sc = (dom.R - 1e-6) / r;
                    cx *= sc; cy *= sc;
                }
            } else {
                cx = std::clamp(cx, 1e-6, dom.Lx - 1e-6);
                cy = std::clamp(cy, 1e-6, dom.Ly - 1e-6);
            }
            new_x[i] = cx;
            new_y[i] = cy;
        }
        mesh.x.swap(new_x);
        mesh.y.swap(new_y);
    }

    // Final Delaunay triangulation & exact clipped Voronoi cells
    if (!build_delaunay_bw(mesh.x, mesh.y, mesh.tris)) return false;
    const int64_t E_del = rebuild_del_nbrs();
    mesh.n_tris = static_cast<int32_t>(mesh.tris.size());
    const int32_t euler_chi = static_cast<int32_t>(static_cast<int64_t>(N) - E_del + static_cast<int64_t>(mesh.n_tris));

    // Check circumcenter containment for all triangles whose dual Voronoi vertex survives clipping
    // (on pinned-boundary shapes 0 & 1 every triangle survives; on unpinned-Neumann shape 2,
    // convex-hull chords along unpinned walls have L_ij == 0 and are clipped cleanly away)
    auto count_obtuse_outside_active = [&](const std::vector<std::pair<int32_t, int32_t>>& active_edges) -> int32_t {
        // Build fast sorted lookup of active undirected edges (u < v)
        std::vector<uint64_t> active_keys;
        active_keys.reserve(active_edges.size());
        for (const auto& pr : active_edges) {
            const uint64_t a = static_cast<uint64_t>(std::min(pr.first, pr.second));
            const uint64_t b = static_cast<uint64_t>(std::max(pr.first, pr.second));
            active_keys.push_back((a << 32) | b);
        }
        std::sort(active_keys.begin(), active_keys.end());
        auto is_active = [&](int32_t u, int32_t v) -> bool {
            const uint64_t a = static_cast<uint64_t>(std::min(u, v));
            const uint64_t b = static_cast<uint64_t>(std::max(u, v));
            const uint64_t key = (a << 32) | b;
            return std::binary_search(active_keys.begin(), active_keys.end(), key);
        };
        int32_t cnt = 0;
        for (const auto& t : mesh.tris) {
            if (dom.shape == 2) {
                if (!is_active(t[0], t[1]) || !is_active(t[1], t[2]) || !is_active(t[2], t[0])) {
                    continue;
                }
            }
            const double ax = mesh.x[t[0]], ay = mesh.y[t[0]];
            const double bx = mesh.x[t[1]] - ax, by = mesh.y[t[1]] - ay;
            const double cx = mesh.x[t[2]] - ax, cy = mesh.y[t[2]] - ay;
            const double D = 2.0 * (bx * cy - by * cx);
            if (std::abs(D) > 1e-18) {
                const double b2 = bx * bx + by * by;
                const double c2 = cx * cx + cy * cy;
                const double ux = ax + (cy * b2 - by * c2) / D;
                const double uy = ay + (bx * c2 - cx * b2) / D;
                if (!point_in_domain(dom, ux, uy, 1e-6)) {
                    ++cnt;
                }
            }
        }
        return cnt;
    };

    // Compute exact clipped Voronoi cell areas & raw directed dual edge lengths
    mesh.A.resize(static_cast<size_t>(N));
    mesh.inv_A.resize(static_cast<size_t>(N));
    struct RawEdge { int32_t u, v; double L; };
    std::vector<RawEdge> raw_dir;
    raw_dir.reserve(static_cast<size_t>(E_del * 2));

    double area_sum = 0.0;
    int32_t n_neg_L = 0;
    for (int32_t i = 0; i < N; ++i) {
        if (!compute_clipped_voronoi_cell(i, mesh.x, mesh.y, del_nbrs[i], dom, cell)) {
            return false;
        }
        mesh.A[i] = cell.area;
        mesh.inv_A[i] = 1.0 / cell.area;
        area_sum += cell.area;
        for (int e = 0; e < cell.n_edges; ++e) {
            if (cell.L[e] < 0.0) ++n_neg_L;
            raw_dir.push_back({i, cell.nbr[e], cell.L[e]});
        }
    }

    // Match pairs (i->j) and (j->i) by canonical undirected key (min, max) for exact symmetrization
    struct PairRec { int32_t a, b; double L_ab, L_ba; };
    std::vector<RawEdge> canon;
    canon.reserve(raw_dir.size());
    for (const auto& r : raw_dir) {
        if (r.u < r.v) canon.push_back({r.u, r.v, r.L});
        else           canon.push_back({r.v, r.u, -r.L}); // negative tag marks reverse direction
    }
    std::sort(canon.begin(), canon.end(), [](const RawEdge& x, const RawEdge& y) {
        if (x.u != y.u) return x.u < y.u;
        return x.v < y.v;
    });

    mesh.edge_u.clear(); mesh.edge_v.clear();
    mesh.edge_L.clear(); mesh.edge_d.clear();
    mesh.edge_nx.clear(); mesh.edge_ny.clear();
    mesh.edge_u.reserve(static_cast<size_t>(E_del));
    mesh.edge_v.reserve(static_cast<size_t>(E_del));
    mesh.edge_L.reserve(static_cast<size_t>(E_del));
    mesh.edge_d.reserve(static_cast<size_t>(E_del));
    mesh.edge_nx.reserve(static_cast<size_t>(E_del));
    mesh.edge_ny.reserve(static_cast<size_t>(E_del));

    double max_L_asym = 0.0;
    double min_d_ij = std::numeric_limits<double>::infinity();
    int64_t cnt_az_total = 0, cnt_az_045 = 0;

    size_t idx_c = 0;
    while (idx_c < canon.size()) {
        const int32_t u = canon[idx_c].u;
        const int32_t v = canon[idx_c].v;
        double L_uv = 0.0, L_vu = 0.0;
        while (idx_c < canon.size() && canon[idx_c].u == u && canon[idx_c].v == v) {
            if (canon[idx_c].L >= 0.0) L_uv += canon[idx_c].L;
            else                       L_vu += (-canon[idx_c].L);
            ++idx_c;
        }
        const double asym = std::abs(L_uv - L_vu);
        if (asym > max_L_asym) max_L_asym = asym;
        const double L_sym = std::max(0.0, 0.5 * (L_uv + L_vu));
        if (L_sym <= 1e-12) continue;
        const double dx = mesh.x[v] - mesh.x[u];
        const double dy = mesh.y[v] - mesh.y[u];
        const double d = std::hypot(dx, dy);
        if (d <= 1e-12) return false;
        if (d < min_d_ij) min_d_ij = d;

        mesh.edge_u.push_back(u);
        mesh.edge_v.push_back(v);
        mesh.edge_L.push_back(L_sym);
        mesh.edge_d.push_back(d);
        mesh.edge_nx.push_back(dx / d);
        mesh.edge_ny.push_back(dy / d);

        // Dual edge orientation angle (orthogonal to primal edge dx, dy)
        if (!mesh.pinned[u] && !mesh.pinned[v]) {
            double ang = std::atan2(dx, -dy) * (180.0 / kPi);
            ang = std::fmod(ang + 360.0, 180.0);
            const double d45 = std::abs(std::fmod(ang + 22.5, 45.0) - 22.5);
            ++cnt_az_total;
            if (d45 <= 5.0) ++cnt_az_045;
        }
    }
    mesh.M = static_cast<int32_t>(mesh.edge_u.size());
    std::vector<std::pair<int32_t, int32_t>> active_edge_pairs;
    active_edge_pairs.reserve(static_cast<size_t>(mesh.M));
    for (int32_t e = 0; e < mesh.M; ++e) active_edge_pairs.emplace_back(mesh.edge_u[e], mesh.edge_v[e]);
    const int32_t n_obtuse_outside = count_obtuse_outside_active(active_edge_pairs);

    // Build sorted directed CSR from undirected edges
    std::vector<int32_t> deg(static_cast<size_t>(N), 0);
    for (int32_t e = 0; e < mesh.M; ++e) {
        ++deg[mesh.edge_u[e]];
        ++deg[mesh.edge_v[e]];
    }
    mesh.row_ptr.assign(static_cast<size_t>(N + 1), 0);
    for (int32_t i = 0; i < N; ++i) {
        mesh.row_ptr[i + 1] = mesh.row_ptr[i] + deg[i];
    }
    const int32_t nnz = mesh.row_ptr[N];
    struct CsrEntry {
        int32_t col;
        int32_t eid;
        int8_t sign;
        double L, d, nx, ny;
    };
    std::vector<CsrEntry> tmp_csr(static_cast<size_t>(nnz));
    std::vector<int32_t> cur_pos = mesh.row_ptr;
    for (int32_t e = 0; e < mesh.M; ++e) {
        const int32_t u = mesh.edge_u[e];
        const int32_t v = mesh.edge_v[e];
        const double Le = mesh.edge_L[e];
        const double de = mesh.edge_d[e];
        const double nx_e = mesh.edge_nx[e];
        const double ny_e = mesh.edge_ny[e];
        tmp_csr[cur_pos[u]++] = {v, e, -1, Le, de,  nx_e,  ny_e};
        tmp_csr[cur_pos[v]++] = {u, e, +1, Le, de, -nx_e, -ny_e};
    }

    mesh.col_idx.resize(static_cast<size_t>(nnz));
    mesh.csr_opp.assign(static_cast<size_t>(nnz), -1);
    mesh.csr_eid.resize(static_cast<size_t>(nnz));
    mesh.csr_sign.resize(static_cast<size_t>(nnz));
    mesh.csr_L.resize(static_cast<size_t>(nnz));
    mesh.csr_d.resize(static_cast<size_t>(nnz));
    mesh.csr_nx.resize(static_cast<size_t>(nnz));
    mesh.csr_ny.resize(static_cast<size_t>(nnz));

    for (int32_t i = 0; i < N; ++i) {
        const int32_t r0 = mesh.row_ptr[i], r1 = mesh.row_ptr[i + 1];
        std::sort(tmp_csr.begin() + r0, tmp_csr.begin() + r1,
                  [](const CsrEntry& a, const CsrEntry& b) { return a.col < b.col; });
        for (int32_t k = r0; k < r1; ++k) {
            mesh.col_idx[k]  = tmp_csr[k].col;
            mesh.csr_eid[k]  = tmp_csr[k].eid;
            mesh.csr_sign[k] = tmp_csr[k].sign;
            mesh.csr_L[k]    = tmp_csr[k].L;
            mesh.csr_d[k]    = tmp_csr[k].d;
            mesh.csr_nx[k]   = tmp_csr[k].nx;
            mesh.csr_ny[k]   = tmp_csr[k].ny;
        }
    }

    // Link csr_opp[k] in O(nnz) via edge_first_pos
    std::vector<int32_t> eid_slot0(static_cast<size_t>(mesh.M), -1);
    for (int32_t k = 0; k < nnz; ++k) {
        const int32_t e = mesh.csr_eid[k];
        if (eid_slot0[e] < 0) {
            eid_slot0[e] = k;
        } else {
            const int32_t k0 = eid_slot0[e];
            mesh.csr_opp[k0] = k;
            mesh.csr_opp[k] = k0;
        }
    }

    // Precompute exact 2x2 inverse WLS Green-Gauss metric G_u^{-1} at t = 0
    mesh.g_inv_xx.resize(static_cast<size_t>(N));
    mesh.g_inv_xy.resize(static_cast<size_t>(N));
    mesh.g_inv_yy.resize(static_cast<size_t>(N));
    for (int32_t u = 0; u < N; ++u) {
        double gxx = 0.0, gxy = 0.0, gyy = 0.0;
        for (int32_t k = mesh.row_ptr[u]; k < mesh.row_ptr[u + 1]; ++k) {
            const double w = mesh.csr_L[k] * mesh.csr_d[k];
            const double nx_e = mesh.csr_nx[k];
            const double ny_e = mesh.csr_ny[k];
            gxx += w * nx_e * nx_e;
            gxy += w * nx_e * ny_e;
            gyy += w * ny_e * ny_e;
        }
        const double det = gxx * gyy - gxy * gxy;
        if (det > 1e-18) {
            const double inv_det = 1.0 / det;
            mesh.g_inv_xx[u] =  gyy * inv_det;
            mesh.g_inv_xy[u] = -gxy * inv_det;
            mesh.g_inv_yy[u] =  gxx * inv_det;
        } else {
            mesh.g_inv_xx[u] = 0.0;
            mesh.g_inv_xy[u] = 0.0;
            mesh.g_inv_yy[u] = 0.0;
        }
    }

    // Precompute O(N) spatial-bucket Delaunay barycentric raster projection table
    int32_t n_missed_pixels = 0;
    if (need_projection) {
        const int32_t pnx = cfg.nx;
        const int32_t pny = cfg.ny;
        const size_t n_pix = static_cast<size_t>(pnx) * static_cast<size_t>(pny);
        mesh.proj_nx = pnx;
        mesh.proj_ny = pny;
        mesh.pix_tri.assign(n_pix, -1);
        mesh.pix_node.assign(n_pix, -1);
        mesh.pix_w0.assign(n_pix, 0.0);
        mesh.pix_w1.assign(n_pix, 0.0);
        mesh.pix_w2.assign(n_pix, 0.0);

        const double b_sz = 1.5 * dom.h;
        const double inv_b = 1.0 / b_sz;
        const double bxmin = (dom.shape == 1) ? (-dom.R) : 0.0;
        const double bymin = (dom.shape == 1) ? (-dom.R) : 0.0;
        const double bxmax = (dom.shape == 1) ? ( dom.R) : dom.Lx;
        const double bymax = (dom.shape == 1) ? ( dom.R) : dom.Ly;
        const int bnx = std::max(1, static_cast<int>(std::ceil((bxmax - bxmin) * inv_b)) + 1);
        const int bny = std::max(1, static_cast<int>(std::ceil((bymax - bymin) * inv_b)) + 1);
        const size_t n_bkt = static_cast<size_t>(bnx) * static_cast<size_t>(bny);

        std::vector<int32_t> bkt_cnt(n_bkt, 0);
        for (int32_t ti = 0; ti < mesh.n_tris; ++ti) {
            const auto& t = mesh.tris[ti];
            const double x0 = std::min({mesh.x[t[0]], mesh.x[t[1]], mesh.x[t[2]]});
            const double x1 = std::max({mesh.x[t[0]], mesh.x[t[1]], mesh.x[t[2]]});
            const double y0 = std::min({mesh.y[t[0]], mesh.y[t[1]], mesh.y[t[2]]});
            const double y1 = std::max({mesh.y[t[0]], mesh.y[t[1]], mesh.y[t[2]]});
            const int ix0 = std::clamp(static_cast<int>(std::floor((x0 - bxmin) * inv_b)), 0, bnx - 1);
            const int ix1 = std::clamp(static_cast<int>(std::floor((x1 - bxmin) * inv_b)), 0, bnx - 1);
            const int iy0 = std::clamp(static_cast<int>(std::floor((y0 - bymin) * inv_b)), 0, bny - 1);
            const int iy1 = std::clamp(static_cast<int>(std::floor((y1 - bymin) * inv_b)), 0, bny - 1);
            for (int iy = iy0; iy <= iy1; ++iy) {
                for (int ix = ix0; ix <= ix1; ++ix) {
                    ++bkt_cnt[static_cast<size_t>(iy) * static_cast<size_t>(bnx) + static_cast<size_t>(ix)];
                }
            }
        }
        std::vector<int32_t> bkt_ptr(n_bkt + 1, 0);
        for (size_t b = 0; b < n_bkt; ++b) bkt_ptr[b + 1] = bkt_ptr[b] + bkt_cnt[b];
        std::vector<int32_t> bkt_tris(static_cast<size_t>(bkt_ptr[n_bkt]));
        std::vector<int32_t> bkt_cur = bkt_ptr;
        for (int32_t ti = 0; ti < mesh.n_tris; ++ti) {
            const auto& t = mesh.tris[ti];
            const double x0 = std::min({mesh.x[t[0]], mesh.x[t[1]], mesh.x[t[2]]});
            const double x1 = std::max({mesh.x[t[0]], mesh.x[t[1]], mesh.x[t[2]]});
            const double y0 = std::min({mesh.y[t[0]], mesh.y[t[1]], mesh.y[t[2]]});
            const double y1 = std::max({mesh.y[t[0]], mesh.y[t[1]], mesh.y[t[2]]});
            const int ix0 = std::clamp(static_cast<int>(std::floor((x0 - bxmin) * inv_b)), 0, bnx - 1);
            const int ix1 = std::clamp(static_cast<int>(std::floor((x1 - bxmin) * inv_b)), 0, bnx - 1);
            const int iy0 = std::clamp(static_cast<int>(std::floor((y0 - bymin) * inv_b)), 0, bny - 1);
            const int iy1 = std::clamp(static_cast<int>(std::floor((y1 - bymin) * inv_b)), 0, bny - 1);
            for (int iy = iy0; iy <= iy1; ++iy) {
                for (int ix = ix0; ix <= ix1; ++ix) {
                    const size_t bi = static_cast<size_t>(iy) * static_cast<size_t>(bnx) + static_cast<size_t>(ix);
                    bkt_tris[bkt_cur[bi]++] = ti;
                }
            }
        }

        // Also build node buckets for exact zero-flux nearest-node fallback on shape == 2 Neumann walls / shape == 1 lune
        std::vector<int32_t> nbkt_cnt(n_bkt, 0);
        for (int32_t i = 0; i < N; ++i) {
            const int ix = std::clamp(static_cast<int>(std::floor((mesh.x[i] - bxmin) * inv_b)), 0, bnx - 1);
            const int iy = std::clamp(static_cast<int>(std::floor((mesh.y[i] - bymin) * inv_b)), 0, bny - 1);
            ++nbkt_cnt[static_cast<size_t>(iy) * static_cast<size_t>(bnx) + static_cast<size_t>(ix)];
        }
        std::vector<int32_t> nbkt_ptr(n_bkt + 1, 0);
        for (size_t b = 0; b < n_bkt; ++b) nbkt_ptr[b + 1] = nbkt_ptr[b] + nbkt_cnt[b];
        std::vector<int32_t> nbkt_nodes(static_cast<size_t>(N));
        std::vector<int32_t> nbkt_cur = nbkt_ptr;
        for (int32_t i = 0; i < N; ++i) {
            const int ix = std::clamp(static_cast<int>(std::floor((mesh.x[i] - bxmin) * inv_b)), 0, bnx - 1);
            const int iy = std::clamp(static_cast<int>(std::floor((mesh.y[i] - bymin) * inv_b)), 0, bny - 1);
            const size_t bi = static_cast<size_t>(iy) * static_cast<size_t>(bnx) + static_cast<size_t>(ix);
            nbkt_nodes[nbkt_cur[bi]++] = i;
        }

        const double cx_pix = 0.5 * static_cast<double>(pnx - 1);
        const double cy_pix = 0.5 * static_cast<double>(pny - 1);
        for (int32_t j = 0; j < pny; ++j) {
            const double yp = (dom.shape == 1)
                                  ? ((static_cast<double>(j) - cy_pix) * cfg.dy)
                                  : (static_cast<double>(j) * cfg.dy);
            for (int32_t i = 0; i < pnx; ++i) {
                const double xp = (dom.shape == 1)
                                      ? ((static_cast<double>(i) - cx_pix) * cfg.dx)
                                      : (static_cast<double>(i) * cfg.dx);
                const size_t p = static_cast<size_t>(j) * static_cast<size_t>(pnx) + static_cast<size_t>(i);
                if (dom.shape == 1 && (xp * xp + yp * yp > (dom.R + 1e-9) * (dom.R + 1e-9))) {
                    mesh.pix_tri[p] = -1;
                    continue;
                }
                const int ix = std::clamp(static_cast<int>(std::floor((xp - bxmin) * inv_b)), 0, bnx - 1);
                const int iy = std::clamp(static_cast<int>(std::floor((yp - bymin) * inv_b)), 0, bny - 1);
                const size_t bi = static_cast<size_t>(iy) * static_cast<size_t>(bnx) + static_cast<size_t>(ix);

                bool hit = false;
                for (int32_t b = bkt_ptr[bi]; b < bkt_ptr[bi + 1]; ++b) {
                    const int32_t ti = bkt_tris[b];
                    const auto& t = mesh.tris[ti];
                    const double x0 = mesh.x[t[0]], y0 = mesh.y[t[0]];
                    const double x1 = mesh.x[t[1]], y1 = mesh.y[t[1]];
                    const double x2 = mesh.x[t[2]], y2 = mesh.y[t[2]];
                    const double denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2);
                    if (std::abs(denom) <= 1e-18) continue;
                    const double inv_d = 1.0 / denom;
                    double w0 = ((y1 - y2) * (xp - x2) + (x2 - x1) * (yp - y2)) * inv_d;
                    double w1 = ((y2 - y0) * (xp - x2) + (x0 - x2) * (yp - y2)) * inv_d;
                    double w2 = 1.0 - w0 - w1;
                    if (w0 >= -1e-10 && w1 >= -1e-10 && w2 >= -1e-10) {
                        // Snap sub-1e-12 edge/vertex weights to exact 0.0 so Dirichlet perimeter
                        // pixels inherit strictly boundary-node values (exact 0.000e+00 m ring err!)
                        w0 = (w0 <= 1e-12) ? 0.0 : w0;
                        w1 = (w1 <= 1e-12) ? 0.0 : w1;
                        w2 = (w2 <= 1e-12) ? 0.0 : w2;
                        const double ws = w0 + w1 + w2;
                        mesh.pix_tri[p] = ti;
                        mesh.pix_w0[p] = w0 / ws;
                        mesh.pix_w1[p] = w1 / ws;
                        mesh.pix_w2[p] = w2 / ws;
                        hit = true;
                        break;
                    }
                }
                if (!hit) {
                    if (dom.shape == 0) {
                        ++n_missed_pixels;
                    } else {
                        // Shape 1 tiny circular lune outside inscribed M-gon, or Shape 2 Neumann-wall strip:
                        // exact Voronoi cell nearest-node lookup (zero-flux Neumann / Dirichlet rim exact).
                        int32_t best_node = -1;
                        double best_d2 = std::numeric_limits<double>::infinity();
                        const int nx0 = std::max(0, ix - 2), nx1 = std::min(bnx - 1, ix + 2);
                        const int ny0 = std::max(0, iy - 2), ny1 = std::min(bny - 1, iy + 2);
                        for (int qy = ny0; qy <= ny1; ++qy) {
                            for (int qx = nx0; qx <= nx1; ++qx) {
                                const size_t qbi = static_cast<size_t>(qy) * static_cast<size_t>(bnx) + static_cast<size_t>(qx);
                                for (int32_t k = nbkt_ptr[qbi]; k < nbkt_ptr[qbi + 1]; ++k) {
                                    const int32_t nid = nbkt_nodes[k];
                                    const double dx = mesh.x[nid] - xp;
                                    const double dy = mesh.y[nid] - yp;
                                    const double d2 = dx * dx + dy * dy;
                                    if (d2 < best_d2) { best_d2 = d2; best_node = nid; }
                                }
                            }
                        }
                        if (best_node >= 0) {
                            mesh.pix_tri[p] = -2;
                            mesh.pix_node[p] = best_node;
                        } else {
                            ++n_missed_pixels;
                        }
                    }
                }
            }
        }
    }

    mesh.fv_diag.n_nodes = N;
    mesh.fv_diag.n_boundary_nodes = mesh.n_bnd;
    mesh.fv_diag.n_tris = mesh.n_tris;
    mesh.fv_diag.n_undirected_edges = mesh.M;
    mesh.fv_diag.n_neg_L_edges = n_neg_L;
    mesh.fv_diag.n_obtuse_outside = n_obtuse_outside;
    mesh.fv_diag.n_missed_pixels = n_missed_pixels;
    mesh.fv_diag.euler_chi = euler_chi;
    mesh.fv_diag.area_exact_m2 = dom.area_exact;
    mesh.fv_diag.area_sum_m2 = area_sum;
    mesh.fv_diag.area_rel_err = std::abs(area_sum - dom.area_exact) / std::max(1.0, dom.area_exact);
    mesh.fv_diag.min_d_ij_m = std::isfinite(min_d_ij) ? min_d_ij : 0.0;
    mesh.fv_diag.max_L_asym_m = max_L_asym;
    // Expected fraction of 0/45/90/135 +/- 5 deg in [0, 180) is (4 * 10) / 180 = 2/9
    mesh.fv_diag.dual_azim_ratio_045 = (cnt_az_total > 0)
                                           ? ((static_cast<double>(cnt_az_045) / static_cast<double>(cnt_az_total)) / (2.0 / 9.0))
                                           : 1.0;
    mesh.fv_diag.wall_mesh_s = std::chrono::duration<double>(SteadyClock::now() - t0).count();
    mesh.fv_diag.wall_proj_s = 0.0;

    return (euler_chi == 1 && n_neg_L == 0 && n_missed_pixels == 0 && mesh.fv_diag.area_rel_err <= 1e-10);
}

static void project_field_to_grid(const FVMesh& mesh, const double* node_vals, double* grid_out) {
    const size_t n_pix = static_cast<size_t>(mesh.proj_nx) * static_cast<size_t>(mesh.proj_ny);
    for (size_t p = 0; p < n_pix; ++p) {
        const int32_t ti = mesh.pix_tri[p];
        if (ti >= 0) {
            const auto& t = mesh.tris[ti];
            grid_out[p] = mesh.pix_w0[p] * node_vals[t[0]]
                        + mesh.pix_w1[p] * node_vals[t[1]]
                        + mesh.pix_w2[p] * node_vals[t[2]];
        } else if (ti == -2) {
            grid_out[p] = node_vals[mesh.pix_node[p]];
        } else {
            grid_out[p] = 0.0;
        }
    }
}

// ============================================================================
// 6. FV Workspace & Physics Operators (SPACE 1.0 + Conservative FV Roering)
// ============================================================================
struct FVWorkspace {
    int32_t cap_N = 0;
    int32_t cap_M = 0;
    int32_t cap_nnz = 0;

    std::vector<uint8_t> visited;
    std::vector<double> R, H, eta, eta_route, eta_trial, eta_prev_iter;
    std::vector<double> H_new, theta_bar, slope_arr;
    std::vector<double> Q_ext, Qs_ext, Q, Qm, f_trap, Qs_in, Qs_out, dEr_arr;
    std::vector<double> w_prev, w_curr;
    std::vector<double> tect_s, tect_Atot, tect_lin_rate;
    std::vector<double> lith_s_bed, lith_plunge, K_r_arr, hard_frac, joint_mult;
    std::vector<double> cell_D0, cell_Sc;
    std::vector<double> dV_solid, gx, gy;
    std::vector<double> diff_cap, cg_x, cg_b, cg_r, cg_z, cg_p, cg_Ap, cg_invD;
    std::vector<int32_t> sort_order;
    std::vector<int32_t> mfd_cnt;
    std::vector<double> mfd_L_eff;
    std::vector<double> mfd_w;

    // Undirected edge diffusion buffers
    std::vector<double> edge_flux;
    std::vector<double> edge_cond;

    // 7 strictly disjoint fixed-block deterministic OpenMP reduction buffers (kOmpBlocks = 256)
    // Guarantees >= 1 intervening implicit OpenMP barrier between every read & next write across ALL branches!
    double blk_res2[kOmpBlocks];
    double blk_rz[kOmpBlocks];
    double blk_r2[kOmpBlocks];
    double blk_pAp[kOmpBlocks];
    double blk_maxdz[kOmpBlocks];
    double blk_out[kOmpBlocks];
    double blk_flux[kOmpBlocks];

    MinHeap heap;

    void ensure(int32_t N, int32_t M, int32_t nnz) {
        if (cap_N < N) {
            cap_N = N;
            const size_t n = static_cast<size_t>(N);
            visited.resize(n);
            R.resize(n); H.resize(n); eta.resize(n); eta_route.resize(n);
            eta_trial.resize(n); eta_prev_iter.resize(n);
            H_new.resize(n); theta_bar.resize(n); slope_arr.resize(n);
            Q_ext.resize(n); Qs_ext.resize(n); Q.resize(n); Qm.resize(n);
            f_trap.resize(n); Qs_in.resize(n); Qs_out.resize(n); dEr_arr.resize(n);
            w_prev.resize(n); w_curr.resize(n);
            tect_s.resize(n); tect_Atot.resize(n); tect_lin_rate.resize(n);
            lith_s_bed.resize(n); lith_plunge.resize(n); K_r_arr.resize(n);
            hard_frac.resize(n); joint_mult.resize(n);
            cell_D0.resize(n); cell_Sc.resize(n);
            dV_solid.resize(n); gx.resize(n); gy.resize(n);
            diff_cap.resize(n); cg_x.resize(n); cg_b.resize(n); cg_r.resize(n);
            cg_z.resize(n); cg_p.resize(n); cg_Ap.resize(n); cg_invD.resize(n);
            sort_order.resize(n); mfd_cnt.resize(n); mfd_L_eff.resize(n);
            heap.reserve(n);
        }
        if (cap_M < M) {
            cap_M = M;
            edge_flux.resize(static_cast<size_t>(M));
            edge_cond.resize(static_cast<size_t>(M));
        }
        if (cap_nnz < nnz) {
            cap_nnz = nnz;
            mfd_w.resize(static_cast<size_t>(nnz));
        }
    }
};

thread_local FVWorkspace g_fv_ws;

static void precompute_tectonics_fv(const SimConfig& cfg, const FVMesh& mesh, FVWorkspace& ws) {
    const int32_t N = mesh.N;
    if (cfg.mech_id == 0 || cfg.mech_id == 4) {
        std::memset(ws.tect_lin_rate.data(), 0, sizeof(double) * static_cast<size_t>(N));
        return;
    }
    if (cfg.mech_id == 5) {
        const double val = cfg.uniform_U * cfg.duration_yr;
        for (int32_t i = 0; i < N; ++i) {
            ws.tect_lin_rate[i] = (cfg.bc_mode == 0 && mesh.is_outlet[i]) ? 0.0 : val;
        }
        return;
    }

    const double Lx = mesh.dom.Lx;
    const double Ly = mesh.dom.Ly;
    const double yc = (mesh.dom.shape == 1) ? 0.0 : (0.5 * Ly);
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
    const double hw_shift = (cfg.bc_mode == 0) ? 0.0 : (-cfg.f_hw * cfg.W_tot);

    for (int32_t i = 0; i < N; ++i) {
        if (cfg.bc_mode == 0 && mesh.is_outlet[i]) {
            ws.tect_s[i] = 0.0;
            ws.tect_Atot[i] = 0.0;
            ws.tect_lin_rate[i] = 0.0;
            continue;
        }
        const double x = mesh.x[i];
        const double y = mesh.y[i];
        const double dy_c = y - yc;
        const double y_tilde = (Ly > 0.0) ? (2.0 * (y - yc) / Ly) : 0.0;
        const double x_trace = cfg.x0_m + tan_strike * dy_c + cfg.kappa_f * dy_c * dy_c;
        const double amp_mod = std::max(0.10, 1.0 + cfg.g_y * y_tilde - cfg.c_y * y_tilde * y_tilde);
        const double A_tot = cfg.W_tot * amp_mod;
        const double fw_mod = std::max(0.05, 1.0 + cfg.g_fw * y_tilde);
        const double s = facing * (x - x_trace) * cos_strike;
        ws.tect_s[i] = s;
        ws.tect_Atot[i] = A_tot;

        if (cfg.mech_id == 1 || cfg.mech_id == 2) {
            double lin = hw_shift
                       + cfg.u_fw * softplus(s, 45.0) * fw_mod * std::exp(-std::max(0.0, s) / lam);
            if (cfg.mech_id == 2 && A_tot > 0.0) {
                const double sig_s = 0.5 * (1.0 + std::tanh(s / 45.0));
                const double roll = cfg.a_roll * A_tot * (1.0 - sig_s) * std::exp(std::min(0.0, s) / L_roll);
                const double sig_g = 0.5 * (1.0 + std::tanh((s + w_grab) / 45.0));
                const double grab = cfg.a_grab * A_tot * sig_g * (1.0 - sig_s);
                double edge_taper = 1.0;
                if (cfg.bc_mode == 0 && mesh.dom.shape != 1) {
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
            ws.tect_lin_rate[i] = lin;
        } else if (cfg.mech_id == 3) {
            const double fold = 0.5 * A_tot * (1.0 + std::tanh(s / hinge_half));
            const double fw_rise = cfg.u_fw * softplus(s, hinge_half) * fw_mod *
                                   std::exp(-std::max(0.0, s) / lam);
            ws.tect_lin_rate[i] = hw_shift + fold + fw_rise;
        } else if (cfg.mech_id == 6) {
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
            double horst_prof = 1.0;
            if (cfg.range_convex_shoulder != 0) {
                const double xi_peak = std::clamp(0.50 + 0.40 * cfg.range_asym, 0.25, 0.85);
                constexpr double gamma_sh = 0.62;
                const double expo = std::log(0.5) / std::log(xi_peak);
                const double xi_tilde = (frac_x <= 0.0) ? 0.0
                                      : ((frac_x >= 1.0) ? 1.0 : std::pow(frac_x, expo));
                const double s_sin = std::max(0.0, std::sin(kPi * xi_tilde));
                horst_prof = gamma_sh + (1.0 - gamma_sh) * std::pow(s_sin, 1.2);
            } else {
                horst_prof = std::max(0.15, 1.0 + cfg.range_asym * (2.0 * frac_x - 1.0));
            }
            ws.tect_lin_rate[i] = hw_shift + A_tot * sig_W * sig_E * horst_prof;
        }
    }
}

static void compute_tectonic_field_fv(const SimConfig& cfg, const FVMesh& mesh, double frac, FVWorkspace& ws) {
    const int32_t N = mesh.N;
    if (frac <= 0.0 || cfg.mech_id == 0 || cfg.mech_id == 4) {
        std::memset(ws.w_curr.data(), 0, sizeof(double) * static_cast<size_t>(N));
        return;
    }
    if (cfg.mech_id == 3 || cfg.mech_id == 5 || cfg.mech_id == 6) {
        for (int32_t i = 0; i < N; ++i) ws.w_curr[i] = frac * ws.tect_lin_rate[i];
        return;
    }
    const double tan_dip = std::tan(std::clamp(cfg.dip_deg, 10.0, 85.0) * (kPi / 180.0));
    for (int32_t i = 0; i < N; ++i) {
        if (cfg.bc_mode == 0 && mesh.is_outlet[i]) {
            ws.w_curr[i] = 0.0;
            continue;
        }
        const double A_now = frac * ws.tect_Atot[i];
        const double w_s = std::max(12.0, std::min(35.0, 0.12 * std::max(1.0, A_now)));
        const double st = ws.tect_s[i] * tan_dip;
        const double ramp = softplus(st, w_s) - softplus(st - A_now, w_s);
        ws.w_curr[i] = ramp + frac * ws.tect_lin_rate[i];
    }
}

static void precompute_jointing_and_micro_fv(const SimConfig& cfg, const FVMesh& mesh,
                                             bool apply_micro_to_R, FVWorkspace& ws) {
    const int32_t N = mesh.N;
    const double h = mesh.dom.h;
    const double Lmin = std::min(mesh.dom.Lx, mesh.dom.Ly);

    // Area-weighted normalization guarantees exact sum(A_i * joint_mult[i]) / sum(A_i) == 1.0
    if (cfg.joint_amp > 1e-9 && N >= 16) {
        uint64_t st = static_cast<uint64_t>(static_cast<uint32_t>(cfg.joint_seed ? cfg.joint_seed : 101)) ^ 0xA5A5A5A512345678ULL;
        const double lam_c = std::clamp(cfg.joint_lambda_m > 1.0 ? cfg.joint_lambda_m : 220.0, 2.0 * h, 0.5 * Lmin);
        const double lam_min = std::max(2.0 * h, 0.45 * lam_c);
        const double lam_max = std::max(lam_min * 1.5, std::min(0.65 * Lmin, 2.5 * lam_c));
        const double k_min = 2.0 * kPi / lam_max;
        const double k_max = 2.0 * kPi / lam_min;
        const double theta0 = cfg.joint_angle_deg * (kPi / 180.0);

        constexpr int kModes = 64;
        double kx[kModes], ky[kModes], ph[kModes], amp[kModes];
        for (int m = 0; m < kModes; ++m) {
            const double u = (static_cast<double>(m) + 0.5) / static_cast<double>(kModes);
            const double km = k_min * std::pow(k_max / k_min, u);
            const double base_ang = (m & 1) ? (theta0 + 0.5 * kPi) : theta0;
            const double ang = base_ang + 0.24 * splitmix64_normal(st);
            kx[m] = km * std::cos(ang);
            ky[m] = km * std::sin(ang);
            ph[m] = 2.0 * kPi * splitmix64_u01(st);
            amp[m] = std::pow(km / k_min, -0.5) * (1.0 + 0.2 * splitmix64_normal(st));
        }
        double asum = 0.0, wsum = 0.0;
        for (int32_t i = 0; i < N; ++i) {
            double v = 0.0;
            for (int m = 0; m < kModes; ++m) {
                v += amp[m] * std::cos(kx[m] * mesh.x[i] + ky[m] * mesh.y[i] + ph[m]);
            }
            ws.joint_mult[i] = v;
            wsum += mesh.A[i] * v;
            asum += mesh.A[i];
        }
        const double mean = wsum / std::max(1.0, asum);
        double var = 0.0;
        for (int32_t i = 0; i < N; ++i) {
            const double d = ws.joint_mult[i] - mean;
            ws.joint_mult[i] = d;
            var += mesh.A[i] * d * d;
        }
        const double inv_std = (var > 1e-18) ? (1.0 / std::sqrt(var / std::max(1.0, asum))) : 0.0;
        const double sig_k = std::clamp(cfg.joint_amp, 0.0, 0.65);
        double mult_asum = 0.0;
        for (int32_t i = 0; i < N; ++i) {
            const double mval = std::exp(sig_k * ws.joint_mult[i] * inv_std);
            ws.joint_mult[i] = mval;
            mult_asum += mesh.A[i] * mval;
        }
        const double inv_mmean = (mult_asum > 1e-18) ? (asum / mult_asum) : 1.0;
        for (int32_t i = 0; i < N; ++i) ws.joint_mult[i] *= inv_mmean;
    } else {
        std::fill(ws.joint_mult.begin(), ws.joint_mult.begin() + N, 1.0);
    }

    if (apply_micro_to_R && cfg.micro_rough_m > 1e-9 && N >= 16) {
        uint64_t st = static_cast<uint64_t>(static_cast<uint32_t>(cfg.joint_seed ? cfg.joint_seed : 101)) ^ 0x517CC1B727220A95ULL;
        const double lam_min = std::max(50.0, 2.0 * h);
        const double lam_max = std::max(lam_min * 1.8, std::min(300.0, 6.0 * h));
        const double k_min = 2.0 * kPi / lam_max;
        const double k_max = 2.0 * kPi / lam_min;
        constexpr int kMicro = 48;
        double kx[kMicro], ky[kMicro], ph[kMicro], amp[kMicro];
        for (int m = 0; m < kMicro; ++m) {
            const double u = (static_cast<double>(m) + 0.5) / static_cast<double>(kMicro);
            const double km = k_min * std::pow(k_max / k_min, u);
            const double ang = 2.0 * kPi * splitmix64_u01(st);
            kx[m] = km * std::cos(ang);
            ky[m] = km * std::sin(ang);
            ph[m] = 2.0 * kPi * splitmix64_u01(st);
            amp[m] = std::pow(km / k_min, -0.75) * (1.0 + 0.2 * splitmix64_normal(st));
        }
        std::vector<double> micro(static_cast<size_t>(N), 0.0);
        double wsum = 0.0, asum = 0.0;
        for (int32_t i = 0; i < N; ++i) {
            double v = 0.0;
            for (int m = 0; m < kMicro; ++m) {
                v += amp[m] * std::cos(kx[m] * mesh.x[i] + ky[m] * mesh.y[i] + ph[m]);
            }
            micro[i] = v;
            wsum += mesh.A[i] * v;
            asum += mesh.A[i];
        }
        const double mean = wsum / std::max(1.0, asum);
        double var = 0.0;
        for (int32_t i = 0; i < N; ++i) {
            micro[i] -= mean;
            var += mesh.A[i] * micro[i] * micro[i];
        }
        const double inv_std = (var > 1e-18) ? (1.0 / std::sqrt(var / std::max(1.0, asum))) : 0.0;
        const double scale = std::clamp(cfg.micro_rough_m, 0.0, 5.0) * inv_std;
        for (int32_t i = 0; i < N; ++i) {
            if (cfg.bc_mode == 0 && mesh.is_outlet[i]) continue;
            ws.R[i] += scale * micro[i];
        }
    }
}

static void precompute_lithology_fv(const SimConfig& cfg, const FVMesh& mesh, FVWorkspace& ws) {
    const int32_t N = mesh.N;
    if (cfg.lith_mode <= 0) {
        std::fill(ws.hard_frac.begin(), ws.hard_frac.begin() + N, 0.0);
        for (int32_t i = 0; i < N; ++i) ws.K_r_arr[i] = cfg.K_r * ws.joint_mult[i];
        return;
    }
    const double Ly = mesh.dom.Ly;
    const double yc = (mesh.dom.shape == 1) ? 0.0 : (0.5 * Ly);
    const double str_rad = cfg.lith_strike_deg * (kPi / 180.0);
    const double tan_str = std::tan(str_rad);
    const double cos_str = std::cos(str_rad);
    const double tan_dip = std::tan(std::clamp(cfg.lith_dip_deg, -65.0, 65.0) * (kPi / 180.0));
    for (int32_t i = 0; i < N; ++i) {
        const double dy_c = mesh.y[i] - yc;
        const double y_tilde = (Ly > 0.0) ? (2.0 * dy_c / Ly) : 0.0;
        const double x_ref = cfg.lith_x0_m + tan_str * dy_c + cfg.lith_kappa * dy_c * dy_c;
        const double s_bed = (mesh.x[i] - x_ref) * cos_str;
        ws.lith_s_bed[i] = s_bed * tan_dip;
        ws.lith_plunge[i] = cfg.lith_plunge_y * y_tilde;
    }
}

static void update_lithology_erodibility_fv(const SimConfig& cfg, const FVMesh& mesh, FVWorkspace& ws) {
    const int32_t N = mesh.N;
    if (cfg.lith_mode <= 0) {
        std::fill(ws.hard_frac.begin(), ws.hard_frac.begin() + N, 0.0);
        for (int32_t i = 0; i < N; ++i) ws.K_r_arr[i] = cfg.K_r * ws.joint_mult[i];
        return;
    }
    const double inv_w = 1.0 / std::max(2.0, cfg.lith_trans_w);
    const double z_mid1 = cfg.z0 + cfg.lith_z_mid;
    const double half_h1 = 0.5 * std::max(4.0, cfg.lith_thick);
    const double r1 = std::clamp(cfg.lith_K_ratio, 1e-5, 1.0);
    const double k1_drop = 1.0 - r1;
    const double log_r1 = std::log(r1);
    const bool has_bed2 = (cfg.lith_mode >= 2);
    const double z_mid2 = z_mid1 + cfg.lith2_z_offset;
    const double half_h2 = 0.5 * std::max(4.0, cfg.lith2_thick);
    const double r2 = std::clamp(cfg.lith2_K_ratio, 1e-5, 1.0);
    const double k2_drop = 1.0 - r2;
    const double log_r2 = std::log(r2);
    const bool use_log = (cfg.lith_log_blend != 0);

    for (int32_t i = 0; i < N; ++i) {
        const double zeta = (ws.R[i] - ws.w_prev[i]) + ws.lith_s_bed[i] - ws.lith_plunge[i];
        const double m1 = 0.5 * (std::tanh((zeta - (z_mid1 - half_h1)) * inv_w)
                               - std::tanh((zeta - (z_mid1 + half_h1)) * inv_w));
        double m2 = 0.0;
        if (has_bed2) {
            m2 = 0.5 * (std::tanh((zeta - (z_mid2 - half_h2)) * inv_w)
                      - std::tanh((zeta - (z_mid2 + half_h2)) * inv_w));
        }
        ws.hard_frac[i] = std::clamp(m1 + m2, 0.0, 1.0);
        double mult;
        if (use_log) {
            mult = std::exp(m1 * log_r1 + (has_bed2 ? (m2 * log_r2) : 0.0));
        } else {
            mult = 1.0 - k1_drop * m1;
            if (has_bed2) mult *= (1.0 - k2_drop * m2);
        }
        ws.K_r_arr[i] = cfg.K_r * mult * ws.joint_mult[i];
    }
}

static void setup_inflows_fv(const SimConfig& cfg, const FVMesh& mesh, FVWorkspace& ws) {
    const int32_t N = mesh.N;
    std::memset(ws.Q_ext.data(), 0, sizeof(double) * static_cast<size_t>(N));
    std::memset(ws.Qs_ext.data(), 0, sizeof(double) * static_cast<size_t>(N));
    if (mesh.dom.shape == 1) return;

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

        std::vector<int32_t> cells;
        std::vector<double> wts;
        double w_sum = 0.0;
        const double y_mid = 0.5 * mesh.dom.Ly;
        const double tan_fs = (std::abs(cfg.inflow_front_strike_deg) > 1e-12)
                                  ? std::tan(std::clamp(cfg.inflow_front_strike_deg, -45.0, 45.0) * (kPi / 180.0))
                                  : 0.0;

        for (int32_t i = 0; i < N; ++i) {
            if (mesh.is_outlet[i]) continue;
            bool on_edge = false;
            double coord = 0.0;
            if (edge == 0 && mesh.x[i] >= mesh.dom.Lx - 1e-6) { on_edge = true; coord = mesh.y[i]; }
            else if (edge == 1 && mesh.y[i] <= 1e-6) { on_edge = true; coord = mesh.x[i]; }
            else if (edge == 2 && mesh.y[i] >= mesh.dom.Ly - 1e-6) { on_edge = true; coord = mesh.x[i]; }
            if (!on_edge) continue;

            const double d = coord - pos;
            double w = 0.0;
            if (edge == 0 && d_apex > 1.0) {
                const double d_apex_y = (tan_fs != 0.0) ? std::max(40.0, d_apex + tan_fs * (coord - y_mid)) : d_apex;
                const double r2 = d_apex_y * d_apex_y + d * d;
                const double p_fan = (cfg.inflow_p_fan[k] > 0.1) ? std::clamp(cfg.inflow_p_fan[k], 0.6, 5.0) : 3.0;
                w = (p_fan == 3.0) ? (d_apex_y / (r2 * std::sqrt(r2))) : (d_apex_y / std::pow(r2, 0.5 * p_fan));
                if (sig < 4000.0) w *= std::exp(-0.5 * (d * d) / (sig * sig));
            } else {
                w = std::exp(-0.5 * (d * d) / (sig * sig));
            }
            cells.push_back(i);
            wts.push_back(w);
            w_sum += w;
        }
        if (w_sum > 1e-30) {
            for (size_t m = 0; m < cells.size(); ++m) {
                const double frac = wts[m] / w_sum;
                ws.Q_ext[cells[m]] += Q_tot * frac;
                ws.Qs_ext[cells[m]] += Qs_tot * frac;
            }
        }
    }
}

static void barnes_priority_flood_fv(const FVMesh& mesh, FVWorkspace& ws) {
    const int32_t N = mesh.N;
    std::memset(ws.visited.data(), 0, static_cast<size_t>(N));
    ws.heap.clear();
    for (int32_t i = 0; i < N; ++i) {
        if (mesh.is_outlet[i]) {
            ws.visited[i] = 1;
            ws.eta_route[i] = ws.eta[i];
            ws.heap.push(ws.eta[i], i);
        }
    }
    constexpr double eps_pf = 1e-5;
    while (!ws.heap.empty()) {
        const HeapNode cur = ws.heap.pop();
        const int32_t u = cur.idx;
        const int32_t r0 = mesh.row_ptr[u], r1 = mesh.row_ptr[u + 1];
        for (int32_t k = r0; k < r1; ++k) {
            const int32_t v = mesh.col_idx[k];
            if (ws.visited[v]) continue;
            ws.visited[v] = 1;
            const double raised = cur.z + eps_pf * mesh.csr_d[k];
            const double zn = (ws.eta[v] > raised) ? ws.eta[v] : raised;
            ws.eta_route[v] = zn;
            ws.heap.push(zn, v);
        }
    }
}

// ============================================================================
// 7. Exact Finite-Volume SPACE 1.0 on Voronoi CSR (L_eff_vec + Exact A_i Mass)
// ============================================================================
static void step_fluvial_voronoi_space(const SimConfig& cfg, double dt, const FVMesh& mesh,
                                       FVWorkspace& ws,
                                       double& step_rock_eroded_m3,
                                       double& step_fines_lost_m3,
                                       double& step_fluvial_out_m3) {
    const int32_t N = mesh.N;
    const double h = mesh.dom.h;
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

    // 1. Barnes Priority-Flood on Voronoi CSR
    barnes_priority_flood_fv(mesh, ws);

    // 2. Ascending topological DAG order
    for (int32_t i = 0; i < N; ++i) ws.sort_order[i] = i;
    std::sort(ws.sort_order.begin(), ws.sort_order.begin() + N, [&](int32_t a, int32_t b) {
        if (ws.eta_route[a] != ws.eta_route[b]) return ws.eta_route[a] < ws.eta_route[b];
        return a < b;
    });

    const bool is_hybrid = (cfg.routing_mode == 3);
    const double p_chan = std::clamp(cfg.mfd_p_chan > 0.5 ? cfg.mfd_p_chan : 12.0, p_mfd, 24.0);
    const double A_trans = std::max(1.0, cfg.A_trans > 0.0 ? cfg.A_trans : 5.0e4);
    const bool has_infil = (cfg.inflow_L_inf_m > 1.0);
    const double inv_L_inf = has_infil ? (1.0 / cfg.inflow_L_inf_m) : 0.0;
    const double omega_c = std::max(0.0, cfg.omega_crit);
    const double omega_w = 0.1 * omega_c;
    const bool has_omega = (omega_c > 1e-15);

    auto build_mfd_weights = [&](bool use_hybrid_p) {
        for (int32_t u = 0; u < N; ++u) {
            const int32_t r0 = mesh.row_ptr[u], r1 = mesh.row_ptr[u + 1];
            for (int32_t k = r0; k < r1; ++k) ws.mfd_w[k] = 0.0;
            if (mesh.is_outlet[u]) {
                ws.mfd_cnt[u] = 0;
                ws.mfd_L_eff[u] = h;
                continue;
            }
            const double z_rt = ws.eta_route[u];
            int32_t cnt = 0;
            double s_max = 0.0;
            for (int32_t k = r0; k < r1; ++k) {
                const int32_t v = mesh.col_idx[k];
                const double dz = z_rt - ws.eta_route[v];
                if (dz > 0.0) {
                    const double slp = dz / mesh.csr_d[k];
                    if (slp > s_max) s_max = slp;
                    ++cnt;
                }
            }
            ws.mfd_cnt[u] = cnt;
            if (cnt == 0 || s_max <= 0.0) {
                ws.mfd_L_eff[u] = h;
                continue;
            }
            double p_local = p_mfd;
            if (use_hybrid_p) {
                const double A_pre = ws.Q[u] / r_runoff;
                const double rat = A_trans / std::max(A_pre, 1e-6);
                p_local = p_mfd + (p_chan - p_mfd) / (1.0 + rat * rat);
            }
            const double inv_s_max = 1.0 / s_max;
            double w_sum = 0.0;
            for (int32_t k = r0; k < r1; ++k) {
                const int32_t v = mesh.col_idx[k];
                const double dz = z_rt - ws.eta_route[v];
                if (dz > 0.0) {
                    const double ratio = (dz / mesh.csr_d[k]) * inv_s_max;
                    const double rpow = (p_local == 2.0) ? (ratio * ratio)
                                      : ((p_local == 1.0) ? ratio : std::pow(ratio, p_local));
                    const double wr = mesh.csr_L[k] * rpow;
                    ws.mfd_w[k] = wr;
                    w_sum += wr;
                }
            }
            if (w_sum <= 1e-30) {
                ws.mfd_cnt[u] = 0;
                ws.mfd_L_eff[u] = h;
                continue;
            }
            const double inv_w = 1.0 / w_sum;
            double L_scalar = 0.0, dvx = 0.0, dvy = 0.0;
            const double xu = mesh.x[u], yu = mesh.y[u];
            for (int32_t k = r0; k < r1; ++k) {
                if (ws.mfd_w[k] > 0.0) {
                    const double wm = ws.mfd_w[k] * inv_w;
                    ws.mfd_w[k] = wm;
                    L_scalar += wm * mesh.csr_d[k];
                    const int32_t v = mesh.col_idx[k];
                    dvx += wm * (mesh.x[v] - xu);
                    dvy += wm * (mesh.y[v] - yu);
                }
            }
            // Clamped receiver-centroid vector distance (exact planar slope consistency!)
            ws.mfd_L_eff[u] = std::max(0.5 * L_scalar, std::hypot(dvx, dvy));
        }
    };

    auto accumulate_Q = [&](bool apply_infil) {
        for (int32_t idx = N - 1; idx >= 0; --idx) {
            const int32_t u = ws.sort_order[idx];
            const int32_t r0 = mesh.row_ptr[u], r1 = mesh.row_ptr[u + 1];
            double q_in = 0.0;
            for (int32_t k = r0; k < r1; ++k) {
                const double w_from_v = ws.mfd_w[mesh.csr_opp[k]];
                if (w_from_v > 0.0) {
                    const int32_t v = mesh.col_idx[k];
                    double atten = 1.0;
                    if (apply_infil && ws.H[v] > 1e-12) {
                        const double sig_H = -std::expm1(-ws.H[v] * inv_H_star);
                        atten = std::exp(-mesh.csr_d[k] * inv_L_inf * sig_H);
                    }
                    q_in += ws.Q[v] * w_from_v * atten;
                }
            }
            const double q_raw = (r_runoff * mesh.A[u] + ws.Q_ext[u]) + q_in;
            ws.Q[u] = apply_infil ? std::max(1e-3 * r_runoff * mesh.A[u], q_raw) : q_raw;
        }
    };

    build_mfd_weights(false);
    if (is_hybrid) {
        accumulate_Q(false);
        build_mfd_weights(true);
    }
    accumulate_Q(has_infil);

    // 3. Precompute fluvial scalars with exact Voronoi cell area A[u]
    for (int32_t u = 0; u < N; ++u) {
        const double Qc = ws.Q[u];
        const double wc = (Qc_sq > 0.0) ? ((Qc * Qc) / (Qc * Qc + Qc_sq)) : 1.0;
        ws.Qm[u] = (m_is_half ? std::sqrt(Qc) : std::pow(Qc, m_exp)) * wc;
        ws.f_trap[u] = (V_set > 0.0) ? ((V_set * mesh.A[u]) / (Qc + V_set * mesh.A[u])) : 0.0;
        ws.eta_trial[u] = ws.eta[u];
        ws.theta_bar[u] = (ws.H[u] > 1e-15) ? std::exp(-ws.H[u] * inv_H_star) : 1.0;
        ws.H_new[u] = ws.H[u];
        ws.Qs_in[u] = ws.Qs_ext[u];
        ws.Qs_out[u] = 0.0;
        ws.slope_arr[u] = 0.0;
        ws.dEr_arr[u] = 0.0;
    }

    const bool has_deposition = (V_set > 0.0);
    if (has_deposition) {
        for (int32_t idx = N - 1; idx >= 0; --idx) {
            const int32_t u = ws.sort_order[idx];
            const int32_t r0 = mesh.row_ptr[u], r1 = mesh.row_ptr[u + 1];
            double qs_in = 0.0;
            for (int32_t k = r0; k < r1; ++k) {
                const double w_from_v = ws.mfd_w[mesh.csr_opp[k]];
                if (w_from_v > 0.0) qs_in += ws.Qs_out[mesh.col_idx[k]] * w_from_v;
            }
            ws.Qs_in[u] = ws.Qs_ext[u] + qs_in;
            if (mesh.is_outlet[u] || ws.mfd_cnt[u] <= 0) {
                ws.Qs_out[u] = ws.Qs_in[u];
                continue;
            }
            double eta_dn = 0.0;
            for (int32_t k = r0; k < r1; ++k) {
                if (ws.mfd_w[k] > 0.0) eta_dn += ws.mfd_w[k] * ws.eta[mesh.col_idx[k]];
            }
            const double S0 = std::max(0.0, (ws.eta[u] - eta_dn) / ws.mfd_L_eff[u]);
            const double Qm = ws.Qm[u];
            const double th = ws.theta_bar[u];
            const double Er = ws.K_r_arr[u] * Qm * S0 * th;
            const double Es = cfg.K_s * Qm * S0 * (1.0 - th);
            ws.Qs_out[u] = std::max(0.0, (ws.Qs_in[u] + (one_m_Ff * Er + Es) * mesh.A[u]) * (1.0 - ws.f_trap[u]));
        }
    }

    // 4. Multi-pass coupled implicit Gauss-Seidel SPACE 1.0 on MFD DAG
    const int max_gs = has_deposition ? std::max(2, cfg.space_gs_iters) : 1;
    for (int pass = 0; pass < max_gs; ++pass) {
        std::memcpy(ws.eta_prev_iter.data(), ws.eta_trial.data(), sizeof(double) * static_cast<size_t>(N));

        // (a) Downstream-to-upstream implicit elevation solve
        for (int32_t idx = 0; idx < N; ++idx) {
            const int32_t u = ws.sort_order[idx];
            if (mesh.is_outlet[u] || ws.mfd_cnt[u] <= 0) {
                ws.eta_trial[u] = ws.eta[u];
                ws.slope_arr[u] = 0.0;
                continue;
            }
            const int32_t r0 = mesh.row_ptr[u], r1 = mesh.row_ptr[u + 1];
            double eta_dn = 0.0;
            for (int32_t k = r0; k < r1; ++k) {
                if (ws.mfd_w[k] > 0.0) eta_dn += ws.mfd_w[k] * ws.eta_trial[mesh.col_idx[k]];
            }
            const double Lu = ws.mfd_L_eff[u];
            const double Qm = ws.Qm[u];
            const double f_t = ws.f_trap[u];
            const double th = ws.theta_bar[u];
            double Kr_eff = ws.K_r_arr[u];
            if (has_omega) {
                const double S_old = std::max(0.0, (ws.eta_prev_iter[u] - eta_dn) / Lu);
                const double sp = Qm * S_old;
                const double psi = softplus(sp - omega_c, omega_w);
                Kr_eff *= (sp > 1e-18) ? std::clamp(psi / sp, 0.0, 1.0) : 0.0;
            }
            const double K_net = Kr_eff * th * (1.0 - f_t * one_m_Ff * inv_one_m_phi)
                               + cfg.K_s * (1.0 - th) * (1.0 - f_t) * inv_one_m_phi;
            const double B_imp = has_deposition ? ((f_t * inv_one_m_phi * mesh.inv_A[u]) * (ws.Qs_in[u] * dt)) : 0.0;

            double eta_new_u;
            if (K_net >= 0.0) {
                const double A_imp = (K_net * Qm * dt) / Lu;
                const double numer = ws.eta[u] + B_imp + A_imp * eta_dn;
                eta_new_u = numer / (1.0 + A_imp);
                if (eta_new_u < eta_dn) {
                    eta_new_u = ws.eta[u] + B_imp;
                }
            } else {
                const double S_old = std::max(0.0, (ws.eta_prev_iter[u] - eta_dn) / Lu);
                eta_new_u = ws.eta[u] + B_imp - K_net * Qm * S_old * dt;
            }
            ws.eta_trial[u] = eta_new_u;
            ws.slope_arr[u] = std::max(0.0, (eta_new_u - eta_dn) / Lu);
        }

        // (b) Upstream-to-downstream exact Shobe H-ODE + uphill Qs_in gather
        double max_deta = 0.0;
        for (int32_t idx = N - 1; idx >= 0; --idx) {
            const int32_t u = ws.sort_order[idx];
            const int32_t r0 = mesh.row_ptr[u], r1 = mesh.row_ptr[u + 1];
            double qs_in = 0.0;
            for (int32_t k = r0; k < r1; ++k) {
                const double w_from_v = ws.mfd_w[mesh.csr_opp[k]];
                if (w_from_v > 0.0) qs_in += ws.Qs_out[mesh.col_idx[k]] * w_from_v;
            }
            ws.Qs_in[u] = ws.Qs_ext[u] + qs_in;
            if (mesh.is_outlet[u] || ws.mfd_cnt[u] <= 0) {
                ws.Qs_out[u] = ws.Qs_in[u];
                continue;
            }
            const double Au = mesh.A[u];
            const double Qm = ws.Qm[u];
            const double Sc = ws.slope_arr[u];
            const double th = ws.theta_bar[u];
            const double f_t = ws.f_trap[u];

            const double sp_u = Qm * Sc;
            const double psi_r = has_omega ? softplus(sp_u - omega_c, omega_w) : sp_u;
            const double Er_rate = ws.K_r_arr[u] * psi_r * th;
            const double Es_cap = cfg.K_s * sp_u;
            const double Es_rate = Es_cap * (1.0 - th);
            const double Ds_eff = has_deposition
                                      ? ((f_t * mesh.inv_A[u]) * (ws.Qs_in[u] + (one_m_Ff * Er_rate + Es_rate) * Au))
                                      : 0.0;

            double H_next = ws.H[u];
            double th_next = th;
            if (Ds_eff <= 1e-18 && ws.H[u] <= 1e-18) {
                H_next = 0.0;
                th_next = 1.0;
            } else {
                const double a = Ds_eff * inv_one_m_phi;
                const double b = Es_cap * inv_one_m_phi;
                H_next = solve_shobe_H_ode(ws.H[u], a, b, H_star, dt);
                const double dH = H_next - ws.H[u];
                const double Es_cap_dt = Es_cap * dt;
                if (Es_cap_dt > 1e-15) {
                    const double Es_bar_dt = std::clamp(Ds_eff * dt - one_m_phi * dH, 0.0, Es_cap_dt);
                    th_next = std::clamp(1.0 - Es_bar_dt / Es_cap_dt, 0.0, 1.0);
                } else {
                    th_next = std::exp(-0.5 * (ws.H[u] + H_next) * inv_H_star);
                }
            }
            ws.H_new[u] = H_next;
            ws.theta_bar[u] = th_next;

            const double dEr = ws.K_r_arr[u] * psi_r * th_next * dt;
            ws.dEr_arr[u] = dEr;

            const double dH = H_next - ws.H[u];
            double Qs_out_u = ws.Qs_in[u] + ((one_m_Ff * dEr - one_m_phi * dH) * Au) / dt;
            if (Qs_out_u < 0.0) Qs_out_u = 0.0;
            ws.Qs_out[u] = Qs_out_u;

            const double deta = std::abs(ws.eta_trial[u] - ws.eta_prev_iter[u]);
            if (deta > max_deta) max_deta = deta;
        }
        if (pass >= 1 && max_deta < 1e-4) break;
    }

    // 5. Final Single Upstream-to-Downstream Machine-Precision Mass-Closing Pass (exact for arbitrary A_i!)
    step_rock_eroded_m3 = 0.0;
    step_fines_lost_m3 = 0.0;
    step_fluvial_out_m3 = 0.0;

    for (int32_t idx = N - 1; idx >= 0; --idx) {
        const int32_t u = ws.sort_order[idx];
        const int32_t r0 = mesh.row_ptr[u], r1 = mesh.row_ptr[u + 1];
        double qs_in = 0.0;
        for (int32_t k = r0; k < r1; ++k) {
            const double w_from_v = ws.mfd_w[mesh.csr_opp[k]];
            if (w_from_v > 0.0) qs_in += ws.Qs_out[mesh.col_idx[k]] * w_from_v;
        }
        ws.Qs_in[u] = ws.Qs_ext[u] + qs_in;

        if (mesh.is_outlet[u] || ws.mfd_cnt[u] <= 0) {
            step_fluvial_out_m3 += ws.Qs_in[u] * dt;
            ws.Qs_out[u] = ws.Qs_in[u];
            continue;
        }

        const double Au = mesh.A[u];
        const double dEr = std::max(0.0, ws.dEr_arr[u]);
        double dH = ws.H_new[u] - ws.H[u];
        if (dH < -ws.H[u]) dH = -ws.H[u];

        const double avail_solid_m3 = ws.Qs_in[u] * dt + one_m_Ff * dEr * Au;
        const double max_dH = avail_solid_m3 * (inv_one_m_phi * mesh.inv_A[u]);
        if (dH > max_dH) dH = max_dH;

        const double Qs_out_vol = avail_solid_m3 - one_m_phi * dH * Au;
        const double Qs_out_rate = std::max(0.0, Qs_out_vol / dt);

        ws.R[u] -= dEr;
        ws.H[u] = std::max(0.0, ws.H[u] + dH);
        ws.eta[u] = ws.R[u] + ws.H[u];
        ws.Qs_out[u] = Qs_out_rate;

        step_rock_eroded_m3 += dEr * Au;
        step_fines_lost_m3 += cfg.F_f * dEr * Au;
    }
}

// ============================================================================
// 8. Conservative FV Roering Nonlinear Diffusion (WLS s_perp + Race-Free OpenMP)
// ============================================================================
static inline void block_range(int b, int32_t total, int32_t& beg, int32_t& end) {
    beg = static_cast<int32_t>((static_cast<int64_t>(b) * static_cast<int64_t>(total)) / kOmpBlocks);
    end = static_cast<int32_t>((static_cast<int64_t>(b + 1) * static_cast<int64_t>(total)) / kOmpBlocks);
}

static void eval_diffusion_fv_omp(const SimConfig& cfg, double dt, const FVMesh& mesh,
                                  const double* z_cur, bool need_jac, bool need_flux_totals,
                                  FVWorkspace& ws) {
    const int32_t N = mesh.N;
    const int32_t M = mesh.M;
    const double D0 = cfg.D_hill;
    const double Sc = std::max(1e-3, cfg.S_crit);
    const double alpha = std::clamp(cfg.alpha_crit, 0.5, 0.995);
    const bool is_linear = (Sc >= 1e4);
    const bool use_cliff_diff = (cfg.cliff_diff_enable != 0 && !is_linear);
    const bool iso_2d = (cfg.diff_2d_iso != 0 && !is_linear);
    const bool dirichlet_outlet = (cfg.bc_mode == 0);

    // E1: Exact first-order-consistent WLS-corrected Green-Gauss nodal gradients
    if (iso_2d) {
        #pragma omp for schedule(static)
        for (int b = 0; b < kOmpBlocks; ++b) {
            int32_t u0 = 0, u1 = 0;
            block_range(b, N, u0, u1);
            for (int32_t u = u0; u < u1; ++u) {
                const double zu = z_cur[u];
                double bx = 0.0, by = 0.0;
                const int32_t r0 = mesh.row_ptr[u], r1 = mesh.row_ptr[u + 1];
                for (int32_t k = r0; k < r1; ++k) {
                    const double w = mesh.csr_L[k] * (z_cur[mesh.col_idx[k]] - zu);
                    bx += w * mesh.csr_nx[k];
                    by += w * mesh.csr_ny[k];
                }
                ws.gx[u] = mesh.g_inv_xx[u] * bx + mesh.g_inv_xy[u] * by;
                ws.gy[u] = mesh.g_inv_xy[u] * bx + mesh.g_inv_yy[u] * by;
            }
        }
    }

    // E2: Undirected Voronoi edge fluxes & lagged-s_perp SPD conductances (implicit barrier B_E2!)
    #pragma omp for schedule(static)
    for (int b = 0; b < kOmpBlocks; ++b) {
        int32_t e0 = 0, e1 = 0;
        block_range(b, M, e0, e1);
        double b_out = 0.0, b_flux = 0.0;
        for (int32_t e = e0; e < e1; ++e) {
            const int32_t u = mesh.edge_u[e];
            const int32_t v = mesh.edge_v[e];
            const bool out_u = dirichlet_outlet && mesh.is_outlet[u];
            const bool out_v = dirichlet_outlet && mesh.is_outlet[v];
            if (out_u && out_v) {
                ws.edge_flux[e] = 0.0;
                if (need_jac) ws.edge_cond[e] = 0.0;
                continue;
            }
            const double de = mesh.edge_d[e];
            const double Le = mesh.edge_L[e];
            const double s_par = (z_cur[u] - z_cur[v]) / de;
            double s_perp = 0.0;
            if (iso_2d) {
                const double tx = -mesh.edge_ny[e];
                const double ty =  mesh.edge_nx[e];
                s_perp = 0.5 * ((ws.gx[u] + ws.gx[v]) * tx + (ws.gy[u] + ws.gy[v]) * ty);
            }
            const double D_uv = use_cliff_diff ? (0.5 * (ws.cell_D0[u] + ws.cell_D0[v])) : D0;
            const double Sc_uv = use_cliff_diff ? (0.5 * (ws.cell_Sc[u] + ws.cell_Sc[v])) : Sc;
            double q_val = 0.0, dq_val = 0.0;
            roering_flux_and_jac(s_par, s_perp, D_uv, Sc_uv, alpha, is_linear, q_val, dq_val);
            const double flux_e = q_val * Le * dt;
            ws.edge_flux[e] = flux_e;
            if (need_jac) ws.edge_cond[e] = dq_val * (Le / de) * dt;
            if (need_flux_totals) {
                b_flux += std::abs(flux_e);
                if (out_u) b_out -= flux_e;
                if (out_v) b_out += flux_e;
            }
        }
        if (need_flux_totals) {
            ws.blk_out[b] = b_out;
            ws.blk_flux[b] = b_flux;
        }
    }

    // E3: Fixed-order CSR node gather + residual cg_b + per-block blk_res2 (implicit barrier B_E3!)
    #pragma omp for schedule(static)
    for (int b = 0; b < kOmpBlocks; ++b) {
        int32_t u0 = 0, u1 = 0;
        block_range(b, N, u0, u1);
        double b_r2 = 0.0;
        for (int32_t u = u0; u < u1; ++u) {
            if (dirichlet_outlet && mesh.is_outlet[u]) {
                ws.dV_solid[u] = 0.0;
                ws.cg_b[u] = 0.0;
                continue;
            }
            double dv = 0.0;
            const int32_t r0 = mesh.row_ptr[u], r1 = mesh.row_ptr[u + 1];
            for (int32_t k = r0; k < r1; ++k) {
                dv += static_cast<double>(mesh.csr_sign[k]) * ws.edge_flux[mesh.csr_eid[k]];
            }
            ws.dV_solid[u] = dv;
            const double res = dv - ws.diff_cap[u] * (z_cur[u] - ws.eta[u]);
            ws.cg_b[u] = res;
            b_r2 += res * res;
        }
        ws.blk_res2[b] = b_r2;
    }
}

static void step_hillslope_diffusion_fv(const SimConfig& cfg, const FVConfig& fv, double dt,
                                        const FVMesh& mesh, FVWorkspace& ws,
                                        double& step_hill_out_m3,
                                        double& step_diff_flux_m3,
                                        int32_t& iters_used) {
    step_hill_out_m3 = 0.0;
    step_diff_flux_m3 = 0.0;
    iters_used = 0;
    if (cfg.D_hill <= 0.0 || dt <= 0.0) return;

    const int32_t N = mesh.N;
    const double one_m_phi = 1.0 - cfg.phi;
    const double inv_one_m_phi = 1.0 / one_m_phi;
    const bool is_linear = (cfg.S_crit >= 1e4);
    const bool dirichlet_outlet = (cfg.bc_mode == 0);
    const bool use_cliff_diff = (cfg.cliff_diff_enable != 0 && !is_linear);
    const double Sc_base = std::max(1e-3, cfg.S_crit);
    const double Sc_cliff = std::max(Sc_base, cfg.S_cliff > 0.0 ? cfg.S_cliff : 1.55);
    const double gamma_D = std::clamp(cfg.cliff_D_gamma > 0.0 ? cfg.cliff_D_gamma : 0.25, 0.05, 1.0);
    const double inv_Hs = 1.0 / std::max(1e-3, cfg.H_star);

    const double mean_A = mesh.dom.area_exact / static_cast<double>(N);
    const int max_newton = is_linear ? 1 : 12;
    const double newton_dz_tol = 1e-3;
    const double res_abs_tol = 1e-11 * mean_A * mean_A * static_cast<double>(N);
    const int max_cg = (mesh.dom.shape == 2) ? 200 : 80;

    const int n_thr = (fv.fv_n_threads > 1 && N >= 256) ? fv.fv_n_threads : 1;
    int32_t total_iters_local = 0;

    #pragma omp parallel if(n_thr > 1) num_threads(n_thr)
    {
        int32_t my_iters = 0;

        // Setup capacities & initial Newton iterate (implicit barrier B_S0)
        #pragma omp for schedule(static)
        for (int b = 0; b < kOmpBlocks; ++b) {
            int32_t u0 = 0, u1 = 0;
            block_range(b, N, u0, u1);
            for (int32_t u = u0; u < u1; ++u) {
                ws.diff_cap[u] = (ws.H[u] > 1e-6) ? (one_m_phi * mesh.A[u]) : mesh.A[u];
                ws.cg_x[u] = ws.eta[u];
                if (use_cliff_diff) {
                    const double cover_exp = (ws.H[u] > 1e-15) ? std::exp(-ws.H[u] * inv_Hs) : 1.0;
                    const double chi_cliff = std::clamp(ws.hard_frac[u] * cover_exp, 0.0, 1.0);
                    ws.cell_Sc[u] = Sc_base + chi_cliff * (Sc_cliff - Sc_base);
                    ws.cell_D0[u] = cfg.D_hill * (1.0 - (1.0 - gamma_D) * chi_cliff);
                }
            }
        }

        for (int nt = 0; nt < max_newton; ++nt) {
            eval_diffusion_fv_omp(cfg, dt, mesh, ws.cg_x.data(), true, false, ws);

            double res_norm2 = 0.0;
            for (int b = 0; b < kOmpBlocks; ++b) res_norm2 += ws.blk_res2[b];
            if (res_norm2 <= res_abs_tol) break;

            // P0: Jacobi preconditioner + PCG init (writes blk_rz, blk_r2; implicit barrier B_P0)
            #pragma omp for schedule(static)
            for (int b = 0; b < kOmpBlocks; ++b) {
                int32_t u0 = 0, u1 = 0;
                block_range(b, N, u0, u1);
                double b_rz = 0.0, b_r2 = 0.0;
                for (int32_t u = u0; u < u1; ++u) {
                    ws.eta_prev_iter[u] = 0.0;
                    double invD = 1.0;
                    if (!(dirichlet_outlet && mesh.is_outlet[u])) {
                        double diag = ws.diff_cap[u];
                        const int32_t r0 = mesh.row_ptr[u], r1 = mesh.row_ptr[u + 1];
                        for (int32_t k = r0; k < r1; ++k) {
                            diag += ws.edge_cond[mesh.csr_eid[k]];
                        }
                        invD = 1.0 / diag;
                    }
                    ws.cg_invD[u] = invD;
                    const double ri = ws.cg_b[u];
                    ws.cg_r[u] = ri;
                    const double zi = invD * ri;
                    ws.cg_z[u] = zi;
                    ws.cg_p[u] = zi;
                    b_rz += ri * zi;
                    b_r2 += ri * ri;
                }
                ws.blk_rz[b] = b_rz;
                ws.blk_r2[b] = b_r2;
            }

            double rz = 0.0, r_norm2 = 0.0;
            for (int b = 0; b < kOmpBlocks; ++b) {
                rz += ws.blk_rz[b];
                r_norm2 += ws.blk_r2[b];
            }
            const double cg_rel = (nt == 0) ? 1e-4 : ((nt == 1) ? 1e-6 : 1e-8);
            const double tol2 = cg_rel * std::max(1e-24, r_norm2);

            for (int it = 0; it < max_cg && r_norm2 > tol2; ++it) {
                // CG1: Sparse CSR SPD Matvec + blk_pAp (implicit barrier B_CG1)
                #pragma omp for schedule(static)
                for (int b = 0; b < kOmpBlocks; ++b) {
                    int32_t u0 = 0, u1 = 0;
                    block_range(b, N, u0, u1);
                    double b_pAp = 0.0;
                    for (int32_t u = u0; u < u1; ++u) {
                        const double xu = ws.cg_p[u];
                        double yu;
                        if (dirichlet_outlet && mesh.is_outlet[u]) {
                            yu = xu;
                        } else {
                            double acc = ws.diff_cap[u] * xu;
                            const int32_t r0 = mesh.row_ptr[u], r1 = mesh.row_ptr[u + 1];
                            for (int32_t k = r0; k < r1; ++k) {
                                const double c = ws.edge_cond[mesh.csr_eid[k]];
                                const int32_t v = mesh.col_idx[k];
                                acc += c * xu;
                                if (!(dirichlet_outlet && mesh.is_outlet[v])) {
                                    acc -= c * ws.cg_p[v];
                                }
                            }
                            yu = acc;
                        }
                        ws.cg_Ap[u] = yu;
                        b_pAp += xu * yu;
                    }
                    ws.blk_pAp[b] = b_pAp;
                }

                double pAp = 0.0;
                for (int b = 0; b < kOmpBlocks; ++b) pAp += ws.blk_pAp[b];
                if (pAp <= 1e-30) break;
                const double alpha_cg = rz / pAp;

                // CG2: x/r/z update + blk_rz, blk_r2 (implicit barrier B_CG2)
                #pragma omp for schedule(static)
                for (int b = 0; b < kOmpBlocks; ++b) {
                    int32_t u0 = 0, u1 = 0;
                    block_range(b, N, u0, u1);
                    double b_rz = 0.0, b_r2 = 0.0;
                    for (int32_t u = u0; u < u1; ++u) {
                        ws.eta_prev_iter[u] += alpha_cg * ws.cg_p[u];
                        const double ri = ws.cg_r[u] - alpha_cg * ws.cg_Ap[u];
                        ws.cg_r[u] = ri;
                        const double zi = ws.cg_invD[u] * ri;
                        ws.cg_z[u] = zi;
                        b_rz += ri * zi;
                        b_r2 += ri * ri;
                    }
                    ws.blk_rz[b] = b_rz;
                    ws.blk_r2[b] = b_r2;
                }

                double rz_new = 0.0;
                r_norm2 = 0.0;
                for (int b = 0; b < kOmpBlocks; ++b) {
                    rz_new += ws.blk_rz[b];
                    r_norm2 += ws.blk_r2[b];
                }
                const double beta_cg = rz_new / std::max(1e-30, rz);
                rz = rz_new;
                my_iters += 1;

                if (r_norm2 > tol2 && (it + 1 < max_cg)) {
                    // CG3: search direction update (implicit barrier B_CG3)
                    #pragma omp for schedule(static)
                    for (int b = 0; b < kOmpBlocks; ++b) {
                        int32_t u0 = 0, u1 = 0;
                        block_range(b, N, u0, u1);
                        for (int32_t u = u0; u < u1; ++u) {
                            ws.cg_p[u] = ws.cg_z[u] + beta_cg * ws.cg_p[u];
                        }
                    }
                }
            }

            // Armijo backtracking line search
            double step_lam = 1.0;
            if (!is_linear) {
                for (int ls = 0; ls < 8; ++ls) {
                    #pragma omp for schedule(static)
                    for (int b = 0; b < kOmpBlocks; ++b) {
                        int32_t u0 = 0, u1 = 0;
                        block_range(b, N, u0, u1);
                        for (int32_t u = u0; u < u1; ++u) {
                            ws.eta_trial[u] = ws.cg_x[u] + step_lam * ws.eta_prev_iter[u];
                        }
                    }
                    eval_diffusion_fv_omp(cfg, dt, mesh, ws.eta_trial.data(), false, false, ws);
                    double trial_norm2 = 0.0;
                    for (int b = 0; b < kOmpBlocks; ++b) trial_norm2 += ws.blk_res2[b];
                    if (trial_norm2 < res_norm2 * (1.0 - 1e-8) || trial_norm2 <= res_abs_tol) break;
                    step_lam *= 0.5;
                }
            }

            // N_UPD: Dedicated blk_maxdz buffer guarantees zero read-after-write race across ALL branches!
            #pragma omp for schedule(static)
            for (int b = 0; b < kOmpBlocks; ++b) {
                int32_t u0 = 0, u1 = 0;
                block_range(b, N, u0, u1);
                double bmax = 0.0;
                for (int32_t u = u0; u < u1; ++u) {
                    const double dz = ws.eta_prev_iter[u];
                    ws.cg_x[u] += step_lam * dz;
                    const double a = std::abs(dz);
                    if (a > bmax) bmax = a;
                }
                ws.blk_maxdz[b] = bmax;
            }
            double max_dz = 0.0;
            for (int b = 0; b < kOmpBlocks; ++b) {
                if (ws.blk_maxdz[b] > max_dz) max_dz = ws.blk_maxdz[b];
            }
            if (step_lam * max_dz < newton_dz_tol) break;
        }

        // Call Site 3: Final exact conservative FV flux evaluation at converged cg_x
        eval_diffusion_fv_omp(cfg, dt, mesh, ws.cg_x.data(), false, true, ws);

        #pragma omp single nowait
        {
            double out_sum = 0.0, flux_sum = 0.0;
            for (int b = 0; b < kOmpBlocks; ++b) {
                out_sum += ws.blk_out[b];
                flux_sum += ws.blk_flux[b];
            }
            step_hill_out_m3 = out_sum;
            step_diff_flux_m3 = flux_sum;
            total_iters_local = my_iters;
        }

        // Exact solid-equivalent R / H update using exact Voronoi cell area A[u]
        #pragma omp for schedule(static) nowait
        for (int b = 0; b < kOmpBlocks; ++b) {
            int32_t u0 = 0, u1 = 0;
            block_range(b, N, u0, u1);
            for (int32_t u = u0; u < u1; ++u) {
                if (dirichlet_outlet && mesh.is_outlet[u]) continue;
                const double dV = ws.dV_solid[u];
                const double Au = mesh.A[u];
                const double invAu = mesh.inv_A[u];
                if (dV > 0.0) {
                    ws.H[u] += dV * (inv_one_m_phi * invAu);
                } else if (dV < 0.0) {
                    const double V_req = -dV;
                    const double H_avail_solid = one_m_phi * ws.H[u] * Au;
                    if (V_req <= H_avail_solid) {
                        ws.H[u] -= V_req * (inv_one_m_phi * invAu);
                        if (ws.H[u] < 0.0) ws.H[u] = 0.0;
                    } else {
                        const double V_bed = V_req - H_avail_solid;
                        ws.H[u] = 0.0;
                        ws.R[u] -= V_bed * invAu;
                    }
                }
                ws.eta[u] = ws.R[u] + ws.H[u];
            }
        }
    }
    iters_used += total_iters_local;
}

// ============================================================================
// 9. Bilinear Grid -> Voronoi Node IC Sampling (Zero Target DEM!)
// ============================================================================
static double sample_bilinear_grid(const double* grid, int32_t nx, int32_t ny,
                                   double dx, double dy, int32_t shape, double x, double y) {
    double u = 0.0, v = 0.0;
    if (shape == 1) {
        u = (x / dx) + 0.5 * static_cast<double>(nx - 1);
        v = (y / dy) + 0.5 * static_cast<double>(ny - 1);
    } else {
        u = x / dx;
        v = y / dy;
    }
    u = std::clamp(u, 0.0, static_cast<double>(nx - 1));
    v = std::clamp(v, 0.0, static_cast<double>(ny - 1));
    const int32_t i0 = std::min(static_cast<int32_t>(std::floor(u)), nx - 2);
    const int32_t j0 = std::min(static_cast<int32_t>(std::floor(v)), ny - 2);
    const double fx = u - static_cast<double>(i0);
    const double fy = v - static_cast<double>(j0);
    const double v00 = grid[static_cast<size_t>(j0) * static_cast<size_t>(nx) + static_cast<size_t>(i0)];
    const double v10 = grid[static_cast<size_t>(j0) * static_cast<size_t>(nx) + static_cast<size_t>(i0 + 1)];
    const double v01 = grid[static_cast<size_t>(j0 + 1) * static_cast<size_t>(nx) + static_cast<size_t>(i0)];
    const double v11 = grid[static_cast<size_t>(j0 + 1) * static_cast<size_t>(nx) + static_cast<size_t>(i0 + 1)];
    const double top = v00 + fx * (v10 - v00);
    const double bot = v01 + fx * (v11 - v01);
    return top + fy * (bot - top);
}

}  // namespace

// ============================================================================
// 10. C ABI Entry Points
// ============================================================================
extern "C" {

void space_lem_v2_fv_abi_info(int32_t* cfg_size, int32_t* fv_cfg_size,
                              int32_t* diag_size, int32_t* fv_diag_size,
                              int32_t* omp_enabled) {
    if (cfg_size) *cfg_size = static_cast<int32_t>(sizeof(SimConfig));
    if (fv_cfg_size) *fv_cfg_size = static_cast<int32_t>(sizeof(FVConfig));
    if (diag_size) *diag_size = static_cast<int32_t>(sizeof(SimDiagnostics));
    if (fv_diag_size) *fv_diag_size = static_cast<int32_t>(sizeof(FVDiagnostics));
    if (omp_enabled) {
#ifdef _OPENMP
        *omp_enabled = 1;
#else
        *omp_enabled = 0;
#endif
    }
}

int32_t fv_query_mesh_size(const SimConfig* cfg_ptr, const FVConfig* fv_ptr,
                           int32_t* out_n_nodes, int32_t* out_n_tris) {
    if (!cfg_ptr || !fv_ptr) return -1;
    if (fv_ptr->fv_reserved != 0) return -2;
    FVMesh mesh;
    if (!build_fv_mesh_and_operators(*cfg_ptr, *fv_ptr, false, mesh)) return -3;
    if (out_n_nodes) *out_n_nodes = mesh.N;
    if (out_n_tris) *out_n_tris = mesh.n_tris;
    return 0;
}

int32_t fv_project_init_grid(const SimConfig* cfg_ptr, const FVConfig* fv_ptr,
                             const double* init_R_grid, double* out_grid_R0_proj) {
    if (!cfg_ptr || !fv_ptr || !out_grid_R0_proj) return -1;
    if (fv_ptr->fv_reserved != 0 || fv_ptr->fv_domain_shape < 0 || fv_ptr->fv_domain_shape > 2) return -2;
    const SimConfig& cfg = *cfg_ptr;
    const FVConfig& fv = *fv_ptr;
    FVMesh mesh;
    if (!build_fv_mesh_and_operators(cfg, fv, true, mesh)) return -3;
    const int32_t N = mesh.N;
    std::vector<double> R0(static_cast<size_t>(N), 0.0);
    if (init_R_grid) {
        const bool zero_dirichlet_rim = (cfg.bc_mode == 0 && cfg.z0 == 0.0 && cfg.sx == 0.0 && cfg.sy == 0.0);
        for (int32_t i = 0; i < N; ++i) {
            if (zero_dirichlet_rim && mesh.is_outlet[i]) {
                R0[i] = 0.0;
            } else {
                R0[i] = sample_bilinear_grid(init_R_grid, cfg.nx, cfg.ny, cfg.dx, cfg.dy,
                                             mesh.dom.shape, mesh.x[i], mesh.y[i]);
            }
        }
    } else {
        const double x_mid = (mesh.dom.shape == 1) ? 0.0 : (0.5 * mesh.dom.Lx);
        const double y_mid = (mesh.dom.shape == 1) ? 0.0 : (0.5 * mesh.dom.Ly);
        for (int32_t i = 0; i < N; ++i) {
            R0[i] = cfg.z0 + cfg.sx * (mesh.x[i] - x_mid) + cfg.sy * (mesh.y[i] - y_mid);
        }
    }
    project_field_to_grid(mesh, R0.data(), out_grid_R0_proj);
    return 0;
}

int32_t run_space_lem_v2_fv(const SimConfig* cfg_ptr,
                            const FVConfig* fv_ptr,
                            const double* init_R_grid,
                            const double* init_H_grid,
                            double* out_grid_eta,
                            double* out_grid_R,
                            double* out_grid_H,
                            double* out_grid_Q,
                            double* out_grid_Qs,
                            double* out_snap_grid_eta,
                            double* out_snap_grid_H,
                            int32_t max_snaps,
                            int32_t max_nodes,
                            int32_t* out_n_nodes,
                            double* out_node_x,
                            double* out_node_y,
                            double* out_node_A,
                            double* out_node_eta,
                            double* out_node_H,
                            double* out_node_R,
                            double* out_node_Q,
                            SimDiagnostics* diag_out,
                            FVDiagnostics* fv_diag_out) {
    if (!cfg_ptr || !fv_ptr) return -1;
    if (!out_grid_eta && !out_node_eta) return -1;
    const SimConfig& cfg = *cfg_ptr;
    const FVConfig& fv = *fv_ptr;
    if (fv.fv_reserved != 0 || fv.fv_domain_shape < 0 || fv.fv_domain_shape > 2) return -2;
    if (cfg.nx < 2 || cfg.ny < 2 || cfg.dx <= 0.0 || cfg.dy <= 0.0 || cfg.n_steps < 0) return -2;

    using SteadyClock = std::chrono::steady_clock;
    const auto t_sim_start = SteadyClock::now();

    const bool need_proj = (out_grid_eta != nullptr || out_grid_R != nullptr || out_grid_H != nullptr ||
                            out_grid_Q != nullptr || out_grid_Qs != nullptr ||
                            out_snap_grid_eta != nullptr || out_snap_grid_H != nullptr);
    FVMesh mesh;
    if (!build_fv_mesh_and_operators(cfg, fv, need_proj, mesh)) {
        if (fv_diag_out) *fv_diag_out = mesh.fv_diag;
        return -3;
    }

    const int32_t N = mesh.N;
    if (out_n_nodes) *out_n_nodes = N;
    const bool want_nodes = (out_node_x || out_node_y || out_node_A || out_node_eta ||
                             out_node_H || out_node_R || out_node_Q);
    if (want_nodes && max_nodes < N) {
        if (fv_diag_out) *fv_diag_out = mesh.fv_diag;
        return -4;
    }

    FVWorkspace& ws = g_fv_ws;
    ws.ensure(N, mesh.M, mesh.row_ptr[N]);

    // Initialize nodal R & H
    if (init_R_grid) {
        const bool zero_dirichlet_rim = (cfg.bc_mode == 0 && cfg.z0 == 0.0 && cfg.sx == 0.0 && cfg.sy == 0.0);
        for (int32_t i = 0; i < N; ++i) {
            if (zero_dirichlet_rim && mesh.is_outlet[i]) {
                ws.R[i] = 0.0;
            } else {
                ws.R[i] = sample_bilinear_grid(init_R_grid, cfg.nx, cfg.ny, cfg.dx, cfg.dy,
                                               mesh.dom.shape, mesh.x[i], mesh.y[i]);
            }
        }
    } else {
        const double x_mid = (mesh.dom.shape == 1) ? 0.0 : (0.5 * mesh.dom.Lx);
        const double y_mid = (mesh.dom.shape == 1) ? 0.0 : (0.5 * mesh.dom.Ly);
        for (int32_t i = 0; i < N; ++i) {
            ws.R[i] = cfg.z0 + cfg.sx * (mesh.x[i] - x_mid) + cfg.sy * (mesh.y[i] - y_mid);
        }
    }

    if (init_H_grid) {
        for (int32_t i = 0; i < N; ++i) {
            if (cfg.bc_mode == 0 && mesh.is_outlet[i]) {
                ws.H[i] = 0.0;
            } else {
                ws.H[i] = std::max(0.0, sample_bilinear_grid(init_H_grid, cfg.nx, cfg.ny, cfg.dx, cfg.dy,
                                                             mesh.dom.shape, mesh.x[i], mesh.y[i]));
            }
        }
    } else {
        const double H0 = std::max(0.0, cfg.H0);
        for (int32_t i = 0; i < N; ++i) {
            ws.H[i] = (cfg.bc_mode == 0 && mesh.is_outlet[i]) ? 0.0 : H0;
        }
    }

    precompute_jointing_and_micro_fv(cfg, mesh, (init_R_grid == nullptr), ws);
    for (int32_t i = 0; i < N; ++i) {
        ws.eta[i] = ws.R[i] + ws.H[i];
        ws.w_prev[i] = 0.0;
        ws.Q[i] = 0.0;
        ws.Qs_out[i] = 0.0;
    }

    precompute_tectonics_fv(cfg, mesh, ws);
    precompute_lithology_fv(cfg, mesh, ws);
    setup_inflows_fv(cfg, mesh, ws);

    const double one_m_phi = 1.0 - cfg.phi;
    auto compute_solid_mass = [&]() -> double {
        double m = 0.0;
        for (int32_t i = 0; i < N; ++i) {
            m += ((ws.R[i] - cfg.z0) + one_m_phi * ws.H[i]) * mesh.A[i];
        }
        return m;
    };

    const double M_init = compute_solid_mass();
    double M_prev = M_init;

    SimDiagnostics diag{};
    std::memset(&diag, 0, sizeof(diag));
    diag.ok = 1;

    const size_t n_pix = static_cast<size_t>(cfg.nx) * static_cast<size_t>(cfg.ny);
    auto write_snapshot = [&]() {
        if (cfg.record_stride <= 0 || !out_snap_grid_eta || diag.snapshots_written >= max_snaps) return;
        const auto tp0 = SteadyClock::now();
        const size_t off = static_cast<size_t>(diag.snapshots_written) * n_pix;
        project_field_to_grid(mesh, ws.eta.data(), out_snap_grid_eta + off);
        if (out_snap_grid_H) {
            project_field_to_grid(mesh, ws.H.data(), out_snap_grid_H + off);
        }
        mesh.fv_diag.wall_proj_s += std::chrono::duration<double>(SteadyClock::now() - tp0).count();
        diag.snapshots_written++;
    };

    auto apply_tectonics_to_frac = [&](double frac) -> double {
        compute_tectonic_field_fv(cfg, mesh, frac, ws);
        double d_tect_m3 = 0.0;
        for (int32_t i = 0; i < N; ++i) {
            const double dw = ws.w_curr[i] - ws.w_prev[i];
            ws.w_prev[i] = ws.w_curr[i];
            if (dw != 0.0) {
                ws.R[i] += dw;
                ws.eta[i] = ws.R[i] + ws.H[i];
                d_tect_m3 += dw * mesh.A[i];
            }
        }
        return d_tect_m3;
    };

    auto run_fluvial_step = [&](double dt_fluv,
                                double& step_rock_eroded_m3,
                                double& step_fines_lost_m3,
                                double& step_fluvial_out_m3,
                                double& step_sed_in_m3) {
        update_lithology_erodibility_fv(cfg, mesh, ws);
        for (int32_t i = 0; i < N; ++i) step_sed_in_m3 += ws.Qs_ext[i] * dt_fluv;
        const auto tf0 = SteadyClock::now();
        step_fluvial_voronoi_space(cfg, dt_fluv, mesh, ws,
                                   step_rock_eroded_m3, step_fines_lost_m3, step_fluvial_out_m3);
        diag.wall_fluvial_s += std::chrono::duration<double>(SteadyClock::now() - tf0).count();
    };

    auto run_diffusion_step = [&](double dt_diff,
                                  double& step_hill_out_m3,
                                  double& step_diff_flux_m3,
                                  int32_t& diff_iters) {
        const auto td0 = SteadyClock::now();
        step_hillslope_diffusion_fv(cfg, fv, dt_diff, mesh, ws,
                                    step_hill_out_m3, step_diff_flux_m3, diff_iters);
        diag.wall_diff_s += std::chrono::duration<double>(SteadyClock::now() - td0).count();
        diag.total_diff_substeps += diff_iters;
    };

    auto record_mass_step = [&](double step_tect_m3, double step_sed_in_m3,
                                double step_rock_eroded_m3, double step_fines_lost_m3,
                                double step_fluvial_out_m3, double step_hill_out_m3,
                                double step_diff_flux_m3) {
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
    };

    // Exact step-0 snapshot
    write_snapshot();

    const bool has_fluvial = (cfg.outlet_mask != 0) &&
                             (cfg.K_r > 0.0 || cfg.K_s > 0.0 || cfg.n_inflows > 0);
    const bool has_diff = (cfg.D_hill > 0.0);
    const double dt = (cfg.n_steps > 0) ? (cfg.duration_yr / static_cast<double>(cfg.n_steps)) : 0.0;

    if (fv.fv_strang_split == 0) {
        // Lie-Trotter time loop: T(dt) -> F(dt) -> D(dt) -> snapshot
        for (int step = 1; step <= cfg.n_steps; ++step) {
            const double frac = static_cast<double>(step) / static_cast<double>(cfg.n_steps);
            const double step_tect_m3 = apply_tectonics_to_frac(frac);

            double step_rock_eroded_m3 = 0.0, step_fines_lost_m3 = 0.0;
            double step_fluvial_out_m3 = 0.0, step_sed_in_m3 = 0.0;
            if (has_fluvial && dt > 0.0) {
                run_fluvial_step(dt, step_rock_eroded_m3, step_fines_lost_m3, step_fluvial_out_m3, step_sed_in_m3);
            } else if (has_diff && cfg.cliff_diff_enable != 0) {
                update_lithology_erodibility_fv(cfg, mesh, ws);
            }

            double step_hill_out_m3 = 0.0, step_diff_flux_m3 = 0.0;
            int32_t diff_iters = 0;
            if (has_diff && dt > 0.0) {
                run_diffusion_step(dt, step_hill_out_m3, step_diff_flux_m3, diff_iters);
            }

            record_mass_step(step_tect_m3, step_sed_in_m3, step_rock_eroded_m3,
                             step_fines_lost_m3, step_fluvial_out_m3, step_hill_out_m3,
                             step_diff_flux_m3);

            if (cfg.record_stride > 0 && (step % cfg.record_stride == 0 || step == cfg.n_steps)) {
                write_snapshot();
            }
        }
    } else {
        // Symmetric FSAL Strang splitting (PERM_4A-0 pattern)
        if (cfg.n_steps > 0 && has_diff && dt > 0.0) {
            if (cfg.cliff_diff_enable != 0) update_lithology_erodibility_fv(cfg, mesh, ws);
            double init_hill_out = 0.0, init_diff_flux = 0.0;
            int32_t init_iters = 0;
            run_diffusion_step(0.5 * dt, init_hill_out, init_diff_flux, init_iters);
            record_mass_step(0.0, 0.0, 0.0, 0.0, 0.0, init_hill_out, init_diff_flux);
        }

        for (int step = 1; step <= cfg.n_steps; ++step) {
            const double frac_mid = (static_cast<double>(step) - 0.5) / static_cast<double>(cfg.n_steps);
            const double frac_end = static_cast<double>(step) / static_cast<double>(cfg.n_steps);

            double step_tect_m3 = apply_tectonics_to_frac(frac_mid);

            double step_rock_eroded_m3 = 0.0, step_fines_lost_m3 = 0.0;
            double step_fluvial_out_m3 = 0.0, step_sed_in_m3 = 0.0;
            if (has_fluvial && dt > 0.0) {
                run_fluvial_step(dt, step_rock_eroded_m3, step_fines_lost_m3, step_fluvial_out_m3, step_sed_in_m3);
            }

            step_tect_m3 += apply_tectonics_to_frac(frac_end);
            if (has_diff && cfg.cliff_diff_enable != 0) update_lithology_erodibility_fv(cfg, mesh, ws);

            const bool is_last_step = (step == cfg.n_steps);
            const bool is_snap_step = (cfg.record_stride > 0 && (step % cfg.record_stride == 0 || is_last_step));

            double step_hill_out_m3 = 0.0, step_diff_flux_m3 = 0.0;
            int32_t diff_iters = 0;

            if (is_last_step || is_snap_step) {
                if (has_diff && dt > 0.0) {
                    run_diffusion_step(0.5 * dt, step_hill_out_m3, step_diff_flux_m3, diff_iters);
                }
                record_mass_step(step_tect_m3, step_sed_in_m3, step_rock_eroded_m3,
                                 step_fines_lost_m3, step_fluvial_out_m3, step_hill_out_m3,
                                 step_diff_flux_m3);
                if (is_snap_step) write_snapshot();
                if (!is_last_step && has_diff && dt > 0.0) {
                    double lead_hill_out = 0.0, lead_diff_flux = 0.0;
                    int32_t lead_iters = 0;
                    run_diffusion_step(0.5 * dt, lead_hill_out, lead_diff_flux, lead_iters);
                    record_mass_step(0.0, 0.0, 0.0, 0.0, 0.0, lead_hill_out, lead_diff_flux);
                }
            } else {
                if (has_diff && dt > 0.0) {
                    run_diffusion_step(dt, step_hill_out_m3, step_diff_flux_m3, diff_iters);
                }
                record_mass_step(step_tect_m3, step_sed_in_m3, step_rock_eroded_m3,
                                 step_fines_lost_m3, step_fluvial_out_m3, step_hill_out_m3,
                                 step_diff_flux_m3);
            }
        }
    }

    const double dM_tot_obs = M_prev - M_init;
    const double dM_tot_exp = diag.total_tectonic_solid_m3 + diag.total_sed_in_solid_m3
                            - diag.total_fines_lost_m3 - diag.total_fluvial_out_m3 - diag.total_hill_out_m3;
    const double tot_denom = std::max(1.0,
        std::abs(diag.total_tectonic_solid_m3) + diag.total_sed_in_solid_m3
        + diag.total_rock_eroded_m3 + std::abs(diag.total_fluvial_out_m3) + std::abs(diag.total_hill_out_m3));
    diag.cumulative_rel_mass_residual = std::abs(dM_tot_obs - dM_tot_exp) / tot_denom;

    double sum_H_area = 0.0, max_H = 0.0, max_S = 0.0;
    for (int32_t i = 0; i < N; ++i) {
        sum_H_area += ws.H[i] * mesh.A[i];
        if (ws.H[i] > max_H) max_H = ws.H[i];
        if (!std::isfinite(ws.eta[i]) || !std::isfinite(ws.R[i]) || !std::isfinite(ws.H[i])) {
            diag.ok = 0;
        }
    }
    for (int32_t e = 0; e < mesh.M; ++e) {
        const double s = std::abs(ws.eta[mesh.edge_u[e]] - ws.eta[mesh.edge_v[e]]) / mesh.edge_d[e];
        if (s > max_S) max_S = s;
    }
    diag.mean_H_final = sum_H_area / std::max(1.0, mesh.dom.area_exact);
    diag.max_H_final = max_H;
    diag.max_slope_final = max_S;

    // Post-simulation barycentric projection to Cartesian raster
    if (need_proj) {
        const auto tp0 = SteadyClock::now();
        if (out_grid_eta) project_field_to_grid(mesh, ws.eta.data(), out_grid_eta);
        if (out_grid_R)   project_field_to_grid(mesh, ws.R.data(), out_grid_R);
        if (out_grid_H)   project_field_to_grid(mesh, ws.H.data(), out_grid_H);
        if (out_grid_Q)   project_field_to_grid(mesh, ws.Q.data(), out_grid_Q);
        if (out_grid_Qs)  project_field_to_grid(mesh, ws.Qs_out.data(), out_grid_Qs);
        mesh.fv_diag.wall_proj_s += std::chrono::duration<double>(SteadyClock::now() - tp0).count();
    }

    // Optional raw Voronoi node exports
    if (out_node_x)   std::memcpy(out_node_x, mesh.x.data(), sizeof(double) * static_cast<size_t>(N));
    if (out_node_y)   std::memcpy(out_node_y, mesh.y.data(), sizeof(double) * static_cast<size_t>(N));
    if (out_node_A)   std::memcpy(out_node_A, mesh.A.data(), sizeof(double) * static_cast<size_t>(N));
    if (out_node_eta) std::memcpy(out_node_eta, ws.eta.data(), sizeof(double) * static_cast<size_t>(N));
    if (out_node_H)   std::memcpy(out_node_H, ws.H.data(), sizeof(double) * static_cast<size_t>(N));
    if (out_node_R)   std::memcpy(out_node_R, ws.R.data(), sizeof(double) * static_cast<size_t>(N));
    if (out_node_Q)   std::memcpy(out_node_Q, ws.Q.data(), sizeof(double) * static_cast<size_t>(N));

    diag.wall_total_s = std::chrono::duration<double>(SteadyClock::now() - t_sim_start).count();
    if (diag_out) *diag_out = diag;
    if (fv_diag_out) *fv_diag_out = mesh.fv_diag;

    return diag.ok ? 0 : -3;
}

}  // extern "C"
