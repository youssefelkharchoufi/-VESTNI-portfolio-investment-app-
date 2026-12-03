# Optimization Model — Team 5

---

## 1. Status of the parameters

To avoid confusion, every parameter in this document is labelled as one of the following.

| Status | Meaning |
|---|---|
| **Confirmed** | Fixed by the project structure or the professor's question. |
| **Provisional** | Proposed by Team 5 and used for illustration. It can change and must not be treated as a project requirement. |

| Item | Value | Status |
|---|---|---|
| Asset universe size | $n = 112$ | Confirmed |
| Model family | Cardinality-constrained mean–variance (Markowitz) | Confirmed (Team 5 design) |
| Two portfolios, differing only in the expected-return vector | A (statistical), B (machine learning) | Confirmed |
| Number of selected assets | $5 \le \sum_i z_i \le 10$ | **Provisional** |
| Minimum weight of a selected asset | $l_i = 1\%$ | **Provisional (illustrative)** |
| Maximum weight of a selected asset | $u_i = 30\%$ | **Provisional (illustrative)** |
| Risk-aversion parameter $\lambda$ | not yet chosen | **Open** |

---

## 2. Inputs received by Team 5

| Input | Provided by | Description | Shape |
|---|---|---|---|
| `asset_ids` | Team 2 (Data) | Identifiers of the 112 assets | $n$ |
| `mu_stat` | Team 3 (Statistics) | Statistically estimated expected returns | $n \times 1$ |
| `mu_ml` | Team 4 (Machine Learning) | ML-predicted expected returns | $n \times 1$ |
| `Sigma` | Team 3 (Statistics) | Covariance matrix of asset returns | $n \times n$ |

All vectors and the covariance matrix **must use exactly the same asset ordering**: entry $i$ of `mu_stat`, entry $i$ of `mu_ml`, and row/column $i$ of `Sigma` all refer to asset `asset_ids[i]`.

Team 5 does not estimate returns or covariances and makes no assumption about how Team 4's model works. Expected returns and covariances must also refer to the same time period (for example, both daily or both monthly).

---

## 3. Mathematical model

### 3.1 Notation

| Symbol | Type / dimension | Meaning |
|---|---|---|
| $n$ | integer, $n = 112$ | Number of assets in the universe |
| $i, j$ | indices in $\{1,\dots,n\}$ | Asset indices |
| $w_i$ | continuous, $w_i \ge 0$ | Fraction of total capital allocated to asset $i$ |
| $w$ | vector in $\mathbb{R}^n$ | Vector of all weights $(w_1,\dots,w_n)^\top$ |
| $z_i$ | binary, $z_i \in \{0,1\}$ | $z_i = 1$ if asset $i$ is selected, $0$ otherwise |
| $z$ | vector in $\{0,1\}^n$ | Vector of all selection variables |
| $\mu_i$ | parameter | Expected return of asset $i$ |
| $\mu$ | vector in $\mathbb{R}^n$ | Expected-return vector (`mu_stat` or `mu_ml`, see Section 4) |
| $\Sigma$ | matrix in $\mathbb{R}^{n\times n}$ | Covariance matrix of asset returns; $\Sigma_{ij}$ is the covariance between assets $i$ and $j$ |
| $\lambda$ | scalar, $\lambda \ge 0$ | Risk-aversion parameter: how strongly variance is penalized |
| $l_i,\ u_i$ | parameters, $0 \le l_i \le u_i \le 1$ | Lower and upper allocation bounds for asset $i$ if it is selected |
| $K_{\min},\ K_{\max}$ | integers | Minimum and maximum number of selected assets |

### 3.2 Objective function

We maximize expected portfolio return while penalizing portfolio variance:

$$
\max_{w,z}\quad w^\top \mu \;-\; \lambda\, w^\top \Sigma\, w
$$

Written out term by term:

$$
\max_{w,z}\quad \sum_{i=1}^{n} \mu_i\, w_i \;-\; \lambda \sum_{i=1}^{n}\sum_{j=1}^{n} w_i\, \Sigma_{ij}\, w_j
$$

How to read it:

- $w^\top\mu = \sum_i \mu_i w_i$ is the **expected return** of the portfolio: each asset's expected return weighted by its share of the capital.
- $w^\top\Sigma w = \sum_i\sum_j w_i \Sigma_{ij} w_j$ is the **variance** of the portfolio return. The diagonal terms ($i=j$) are the individual asset variances; the off-diagonal terms capture how assets move together. Two assets that tend to move in opposite directions reduce the portfolio variance, which is the mathematical reason for diversification.
- $\lambda$ sets the trade-off. With $\lambda = 0$ the model only chases expected return; larger $\lambda$ favours low-variance portfolios.

Note that $z$ does not appear in the objective. It acts only through the constraints below.

### 3.3 Constraints

**Budget constraint** — all capital is invested, with no leverage:

$$
\sum_{i=1}^{n} w_i = 1
$$

**Linking (asset selection and allocation) constraints:**

$$
l_i\, z_i \;\le\; w_i \;\le\; u_i\, z_i, \qquad i = 1,\dots,n
$$

**Cardinality constraint:**

$$
K_{\min} \;\le\; \sum_{i=1}^{n} z_i \;\le\; K_{\max}
$$

**Variable domains:**

$$
w_i \ge 0, \qquad z_i \in \{0,1\}, \qquad i = 1,\dots,n
$$

**Current provisional configuration:**

$$
5 \le \sum_{i=1}^{112} z_i \le 10, \qquad l_i = 0.01, \qquad u_i = 0.30
$$

> The 5–10 range and the 1% / 30% bounds are **provisional and illustrative**. They are not confirmed project requirements. The model itself holds for any valid values of $K_{\min}$, $K_{\max}$, $l_i$ and $u_i$.

### 3.4 How the linking constraints work

The pair of inequalities $l_i z_i \le w_i \le u_i z_i$ ties each weight to its selection variable:

| Case | Inequalities become | Meaning |
|---|---|---|
| $z_i = 0$ | $0 \le w_i \le 0$ | Asset $i$ is **not selected** and its weight is forced to exactly $0$. |
| $z_i = 1$ | $l_i \le w_i \le u_i$ | Asset $i$ is **selected** and its weight must lie between its bounds. |

Together with the cardinality constraint, this means the portfolio holds between $K_{\min}$ and $K_{\max}$ assets, and each held asset has a meaningful weight (at least $l_i$, at most $u_i$), so there are no negligible "dust" positions.

### 3.5 Why binary variables are necessary

The rule "a weight is either exactly zero or at least $l_i$" is an **either/or** condition. Its feasible set for $w_i$ is $\{0\} \cup [l_i, u_i]$, which is not an interval and therefore not convex. A purely continuous model cannot express it, because any continuous constraint set containing both $0$ and $l_i$ also contains everything between them. Likewise, "count the number of non-zero weights" is not a continuous function. The binary variable $z_i$ encodes the on/off decision, which makes both the minimum-weight rule and the cardinality limit expressible with linear constraints.

Without $z$ (and with $l_i = 0$), the solution of the plain Markowitz model would typically spread small weights over many assets, which is hard to implement and to interpret.

### 3.6 Conditions for the model to have a solution

For the model to be feasible, the bounds and cardinality limits must be compatible. A necessary and sufficient condition is that some integer $k$ with $K_{\min} \le k \le K_{\max}$ satisfies:

- the $k$ smallest lower bounds sum to at most $1$, and
- the $k$ largest upper bounds sum to at least $1$.

With uniform bounds $l_i = l$ and $u_i = u$, this reads $k\,l \le 1 \le k\,u$ for some admissible $k$. Under the provisional configuration, $k = 5$ gives $0.05 \le 1 \le 1.50$, so the model is feasible. This check is part of the validation step (Section 6).

---

## 4. Portfolio construction

The same model is solved **twice**. The only change is the expected-return vector.

**Portfolio A — Statistical approach**

$$
\max_{w,z}\quad w^\top \mu_{\text{stat}} \;-\; \lambda\, w^\top \Sigma\, w
$$

**Portfolio B — Machine Learning approach**

$$
\max_{w,z}\quad w^\top \mu_{\text{ML}} \;-\; \lambda\, w^\top \Sigma\, w
$$

Both are subject to exactly the constraints of Section 3.3.

| Element | Portfolio A | Portfolio B |
|---|---|---|
| Expected returns | $\mu_{\text{stat}}$ | $\mu_{\text{ML}}$ |
| Asset universe | same | same |
| Covariance matrix $\Sigma$ | same | same |
| Constraints ($K_{\min}, K_{\max}, l_i, u_i$, budget) | same | same |
| Risk aversion $\lambda$ | same | same |
| Optimization procedure and solver settings | same | same |

**Why everything else must be identical.** The research question asks whether the *method used to estimate expected returns* changes the quality of the portfolio. If the two portfolios also differed in universe, risk estimate, constraints, $\lambda$ or solver settings, any difference in results could come from those factors instead, and no conclusion about the return-estimation method would be justified. Holding everything fixed except $\mu$ isolates that single effect.

---

## 5. Mathematical classification

The problem is a **Mixed-Integer Quadratic Program (MIQP)**.

| Property | Explanation |
|---|---|
| **Quadratic objective** | The term $w^\top\Sigma w$ is a quadratic form in $w$: it contains products $w_i w_j$. The return term $w^\top\mu$ is linear. |
| **Continuous allocation variables** | The weights $w_i$ can take any real value in their bounds, since capital can be split in any proportion. |
| **Binary selection variables** | The $z_i$ can only be $0$ or $1$ (asset in or out). |
| **Linear constraints** | The budget, linking and cardinality constraints are all linear in $(w,z)$. |
| **Role of $\Sigma$** | $\Sigma$ converts the weights into portfolio risk. It carries both the individual asset variances and the co-movement between assets. |

Quadratic objective + linear constraints + a mix of continuous and integer variables = MIQP.

### 5.1 Concavity of the objective

Let $f(w) = \mu^\top w - \lambda\, w^\top\Sigma w$. Its Hessian with respect to $w$ is

$$
\nabla^2 f(w) = -2\lambda\,\Sigma .
$$

A covariance matrix is symmetric positive semidefinite (PSD) by construction (in exact arithmetic). If $\lambda \ge 0$, then $2\lambda\Sigma$ is PSD, so $\nabla^2 f \preceq 0$ and $f$ is **concave** in the continuous variables $w$. Maximizing a concave function is the same as minimizing the convex function $-f$.

This needs $\Sigma$ to be PSD in practice, not just in theory. Estimated covariance matrices can have small negative eigenvalues from numerical error or from estimation problems, which is why the validation step checks it (Section 6).

### 5.2 Mixed-integer nature versus convexity

These are two separate properties and should not be confused:

- **Continuous relaxation.** If the binary requirement is relaxed to $0 \le z_i \le 1$, the problem becomes a *convex* quadratic program (concave objective being maximized, linear constraints). Such problems are well understood and can be solved efficiently and reliably.
- **The actual problem.** Requiring $z_i \in \{0,1\}$ makes the feasible set non-convex (a finite union of convex pieces). The whole problem is therefore **not convex**, even though its objective is concave in $w$.

Concavity in $w$ makes each subproblem (for a fixed choice of selected assets) easy. The difficulty comes from the combinatorial choice of *which* assets to select. In general, MIQPs can be hard to solve (the problem class is NP-hard), and **no solver or algorithm is guaranteed to be fast on every instance**. Whether the project's case ($n = 112$, a small $K_{\max}$) solves quickly is an empirical question for the solver implementation, not something this document assumes.

---

## 6. Validation before optimization

The optimization must not start unless all of the following checks pass.

| # | Check | What is verified |
|---|---|---|
| 1 | Input dimensions | `mu_stat` and `mu_ml` have length $n$; `Sigma` is $n \times n$; `asset_ids` has length $n$ (here $n = 112$). |
| 2 | Asset ID consistency and ordering | `asset_ids` are unique, and the ordering used by Teams 3 and 4 matches the ordering of `asset_ids` (for example, by comparing the ID lists or labels each team provides). |
| 3 | Missing or non-finite values | No `NaN`, `inf` or `-inf` in `mu_stat`, `mu_ml` or `Sigma`. |
| 4 | Covariance symmetry | $\Sigma = \Sigma^\top$ within a small numerical tolerance. |
| 5 | Positive semidefiniteness | The smallest eigenvalue of $\Sigma$ is not below $-\varepsilon$ for a small tolerance $\varepsilon$ (this allows for floating-point error). |
| 6 | Feasibility of constraints | $0 \le l_i \le u_i \le 1$; $1 \le K_{\min} \le K_{\max} \le n$; and the bound/cardinality compatibility condition of Section 3.6 holds. Also $\lambda \ge 0$. |

If a check fails, the pipeline should stop with a clear error message rather than silently correct the data. How to handle a covariance matrix that is only slightly non-PSD (for example, a documented repair) is a decision to be taken with Team 3.

### 6.1 Verifying the solution after solving

A solver reporting an "optimal" solution is not enough. After each solve, the returned $(w, z)$ must be checked against the model:

- $\sum_i w_i = 1$ within tolerance;
- $l_i z_i \le w_i \le u_i z_i$ for all $i$ (within tolerance);
- each $z_i$ is $0$ or $1$ (within integrality tolerance), and $K_{\min} \le \sum_i z_i \le K_{\max}$;
- weights are consistent with selection: $z_i = 0 \Rightarrow w_i = 0$;
- the solver status is checked and recorded (optimal, time limit reached, infeasible, ...); a time-limited solve may return a feasible but non-optimal solution, and that must be reported as such.

---

## 7. Comparison and evaluation

Portfolios A and B are compared with the **same metrics, computed in the same way**.

| Metric | Definition | Notes |
|---|---|---|
| Expected return | $w^\top\mu$ | Model-based, not an observed result. |
| Portfolio variance | $w^\top\Sigma w$ | Uses the common $\Sigma$. |
| Portfolio volatility | $\sqrt{w^\top\Sigma w}$ | Standard deviation of portfolio returns. |
| Sharpe ratio | $\dfrac{R_p - r_f}{\sigma_p}$ | $R_p$ is the portfolio return, $\sigma_p$ its volatility, $r_f$ a risk-free rate to be defined in the configuration. |
| Realized out-of-sample return | Return of the fixed weights on data **not** used for estimation or training | The main evidence of real performance. |
| Maximum drawdown | Largest peak-to-trough decline of the portfolio value over the evaluation period | Computed from the out-of-sample portfolio value series. |

Points to respect:

- **Out-of-sample evaluation is essential.** Expected return and variance are computed from estimates built on past data, so a portfolio always looks good on the data used to build it. Realized performance must be measured on a later period that was not used by Team 3 for estimation or by Team 4 for training or tuning. Using future information in any earlier step (**data leakage**) would make the results misleading.
- **Compare expected returns carefully.** A portfolio optimized with $\mu_{\text{ML}}$ naturally scores well on $\mu_{\text{ML}}$, and likewise for $\mu_{\text{stat}}$. Such model-based numbers say how each portfolio fits its own forecast, not which method is better. Realized out-of-sample metrics are the fair basis for comparison.
- **No conclusions in advance.** This document makes no claim about which method performs better. Whether machine learning improves on the statistical approach is the question the project must answer from the results.
- The exact backtesting protocol (training/test split, rebalancing frequency, transaction costs) belongs to the backtesting component and is not defined here.

---

## 8. Integration with the application

### 8.1 Planned architecture

```text
project/
│
├── data/
├── statistics/          # Team 3
├── machine_learning/    # Team 4
├── optimization/        # Team 5
│   ├── model.py
│   ├── solver.py
│   ├── validation.py
│   └── comparison.py
├── backtesting/
└── app.py
```

### 8.2 Responsibilities of the Team 5 modules

| Module | Responsibility |
|---|---|
| `model.py` | Defines the optimization problem: objective, constraints, and the parameters (Section 3), independent of the expected-return source. |
| `solver.py` | Takes the model and solves it, returning the weights $w$, selections $z$ and the solver status. All solver-specific details stay here. |
| `validation.py` | Performs the pre-optimization checks (Section 6) and the post-solution checks (Section 6.1). |
| `comparison.py` | Builds Portfolio A and Portfolio B with identical settings, computes the metrics of Section 7, and exposes the single public entry point below. |

### 8.3 Public interface

```python
compare_portfolios(
    mu_stat,
    mu_ml,
    covariance,
    asset_ids,
    config
)
```

| Python argument | Mathematical object | Description |
|---|---|---|
| `mu_stat` | $\mu_{\text{stat}}$ | Statistical expected returns, length $n$. |
| `mu_ml` | $\mu_{\text{ML}}$ | ML expected returns, length $n$. |
| `covariance` | $\Sigma$ | Covariance matrix, $n \times n$ (called `Sigma` in the Team 3 input table). |
| `asset_ids` | — | Asset identifiers defining the common ordering. |
| `config` | $\lambda,\ K_{\min},\ K_{\max},\ l_i,\ u_i$, ... | Model and solver settings. The same `config` is used for both portfolios, which enforces the controlled comparison of Section 4. |

The function is expected to return, for both portfolios, the selected assets with their weights, the solver status, and the comparison metrics. The exact return structure is still to be defined.

The frontend (`app.py`) only calls `compare_portfolios` and displays what it returns. It does not need to know which solver is used or how the model is formulated.
