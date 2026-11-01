"""Probe helpers for logs/shop01_offer_check*.py: rank AUC, L2 logistic regression, a small MLP with early stopping."""
import numpy as np
import torch


def roc_auc_score(y, score):
    """Rank AUC (ties averaged)."""
    score = np.asarray(score, dtype=float)
    order = np.argsort(score, kind="mergesort")
    r = np.empty(len(score))
    r[order] = np.arange(1, len(score) + 1)
    for v in np.unique(score):
        m = score == v
        if m.sum() > 1:
            r[m] = r[m].mean()
    y = np.asarray(y, bool)
    n1, n0 = int(y.sum()), int((~y).sum())
    return (r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def fit_logistic(X, y, l2=1e-3, steps=2000):
    X = torch.as_tensor(X, dtype=torch.float32); y = torch.as_tensor(y, dtype=torch.float32)
    mu, sd = X.mean(0), X.std(0) + 1e-6
    w = torch.zeros(X.shape[1], requires_grad=True); b = torch.zeros(1, requires_grad=True)
    opt = torch.optim.LBFGS([w, b], max_iter=steps)

    def closure():
        opt.zero_grad()
        loss = torch.nn.functional.binary_cross_entropy_with_logits((X - mu) / sd @ w + b, y) + l2 * (w ** 2).sum()
        loss.backward()
        return loss
    opt.step(closure)
    return lambda Z: ((torch.as_tensor(Z, dtype=torch.float32) - mu) / sd @ w + b).detach().numpy()


def fit_mlp(X, y, seeds, wd=1e-3, epochs=300):
    """64-unit Tanh MLP, early stop on every third fitting seed; can form offer-against-board comparisons."""
    torch.manual_seed(0)
    X = torch.as_tensor(X, dtype=torch.float32); yt = torch.as_tensor(y, dtype=torch.float32)
    mu, sd = X.mean(0), X.std(0) + 1e-6
    Xs = (X - mu) / sd
    va = torch.as_tensor(np.asarray(seeds) % 3 == 0); tr = ~va
    net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], 64), torch.nn.Tanh(), torch.nn.Linear(64, 1))
    opt = torch.optim.Adam(net.parameters(), lr=1e-3, weight_decay=wd)
    best, state = None, None
    for _ in range(epochs):
        opt.zero_grad()
        torch.nn.functional.binary_cross_entropy_with_logits(net(Xs[tr]).squeeze(1), yt[tr]).backward()
        opt.step()
        with torch.no_grad():
            v = float(torch.nn.functional.binary_cross_entropy_with_logits(net(Xs[va]).squeeze(1), yt[va]))
        if best is None or v < best:
            best, state = v, {k: t.clone() for k, t in net.state_dict().items()}
    net.load_state_dict(state)
    return lambda Z: net((torch.as_tensor(Z, dtype=torch.float32) - mu) / sd).squeeze(1).detach().numpy()
