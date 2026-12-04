"""Censoring-aware regression for capped bed occupancy.

Observation model:  D* = x'beta + eps,  eps ~ N(0, sigma(z)^2),
                    observed y = min(D*, c)  (right-censored at capacity c)
Log-likelihood (Tobit type I, right-censored):
    uncensored:  log phi((y - mu)/sigma) - log sigma
    censored:    log(1 - Phi((c - mu)/sigma))
sigma is heteroscedastic: log sigma = gamma0 + gamma1*log(cap) + gamma2*is_icu.
The latent mean mu estimates *true demand*, not occupancy.
"""
from __future__ import annotations

import numpy as np
from scipy import optimize
from scipy.stats import norm


class TobitRegressor:
    def __init__(self, l2: float = 1e-3):
        self.l2 = l2

    @staticmethod
    def _z(X_sigma):
        return np.column_stack([np.ones(len(X_sigma)), X_sigma])

    def fit(self, X, y, c, censored, X_sigma):
        X = np.asarray(X, float)
        self.mu_, self.sd_ = X.mean(0), X.std(0) + 1e-9
        Xs = np.column_stack([np.ones(len(X)), (X - self.mu_) / self.sd_])
        Z = self._z(np.asarray(X_sigma, float))
        y, c, cen = np.asarray(y, float), np.asarray(c, float), np.asarray(censored, bool)
        p, q = Xs.shape[1], Z.shape[1]

        def nll(theta):
            b, g = theta[:p], theta[p:]
            mu, ls = Xs @ b, Z @ g
            s = np.exp(ls)
            grad_mu, grad_ls = np.empty_like(mu), np.empty_like(mu)
            r = (y - mu) / s
            u = ~cen
            ll_u = 0.5 * r[u] ** 2 + ls[u]
            grad_mu[u] = -r[u] / s[u]
            grad_ls[u] = 1 - r[u] ** 2
            z = (c[cen] - mu[cen]) / s[cen]
            logsf = norm.logsf(z)
            lam = np.exp(norm.logpdf(z) - logsf)
            grad_mu[cen] = -lam / s[cen]
            grad_ls[cen] = -lam * z
            f = ll_u.sum() - logsf.sum() + 0.5 * self.l2 * (b[1:] ** 2).sum()
            gb = Xs.T @ grad_mu
            gb[1:] += self.l2 * b[1:]
            gg = Z.T @ grad_ls
            n = len(y)
            return f / n, np.concatenate([gb, gg]) / n

        theta0 = np.zeros(p + q)
        theta0[0] = y.mean()
        theta0[p] = np.log(y.std() + 1e-3)
        res = optimize.minimize(nll, theta0, jac=True, method="L-BFGS-B", options={"maxiter": 2000})
        self.beta_, self.gamma_ = res.x[:p], res.x[p:]
        self.converged_ = bool(res.success)
        return self

    def predict(self, X):
        X = np.asarray(X, float)
        Xs = np.column_stack([np.ones(len(X)), (X - self.mu_) / self.sd_])
        return Xs @ self.beta_

    def predict_sigma(self, X_sigma):
        return np.exp(self._z(np.asarray(X_sigma, float)) @ self.gamma_)


def lgbm_tobit_objective(cap, censored, sigma):
    """Custom LightGBM objective: Tobit negative log-likelihood with known sigma."""
    cap, cen, s = np.asarray(cap, float), np.asarray(censored, bool), np.asarray(sigma, float)

    def obj(preds, data):
        y = data.get_label()
        grad = (preds - y) / s ** 2
        hess = 1.0 / s ** 2
        hess = np.full_like(preds, 1.0) * hess
        z = (cap[cen] - preds[cen]) / s[cen]
        lam = np.exp(norm.logpdf(z) - norm.logsf(z))
        grad[cen] = -lam / s[cen]
        hess[cen] = np.clip(lam * (lam - z), 1e-6, None) / s[cen] ** 2
        return grad, hess

    return obj
