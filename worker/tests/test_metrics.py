from app.metrics import cohens_kappa

def test_perfect_agreement():
    assert cohens_kappa(["a","b","tie"],["a","b","tie"]) == 1.0

def test_disagreement():
    assert cohens_kappa(["a","b"],["b","a"]) == -1.0

def test_empty():
    assert cohens_kappa([],[]) is None
