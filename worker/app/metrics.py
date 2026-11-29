from collections import Counter
def cohens_kappa(labels_a: list[str], labels_b: list[str]) -> float | None:
    pairs=[(a,b) for a,b in zip(labels_a,labels_b) if a is not None and b is not None]
    if not pairs: return None
    n=len(pairs); observed=sum(a==b for a,b in pairs)/n
    ca,cb=Counter(a for a,_ in pairs),Counter(b for _,b in pairs)
    expected=sum(ca[k]*cb[k] for k in set(ca)|set(cb))/(n*n)
    if expected == 1: return 1.0 if observed == 1 else 0.0
    return round((observed-expected)/(1-expected), 4)
