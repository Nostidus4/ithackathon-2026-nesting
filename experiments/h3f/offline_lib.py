def best_per_k(lib, names):
    out = {}
    for n in names:
        k = lib[n][1]
        if k not in out or lib[n][2] < lib[out[k]][2]: out[k] = n
    return {f"b{k}": lib[v] for k, v in out.items()}
