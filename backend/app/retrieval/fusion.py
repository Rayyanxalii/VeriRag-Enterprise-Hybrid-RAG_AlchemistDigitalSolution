"""Reciprocal Rank Fusion (RRF)."""

# Standard value from the original RRF paper. It stops rank 1 from outweighing everything else.
RRF_K = 60


def reciprocal_rank_fusion(rankings: list[list[int]]) -> dict[int, float]:
    """Merge several rankings into one score per id, best first.

    BM25 scores and vector distances use different scales and cannot be added. RRF ignores the
    scores and uses only positions: each list adds 1 / (60 + rank).
    """
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, item_id in enumerate(ranking, start=1):
            scores[item_id] = scores.get(item_id, 0.0) + 1 / (RRF_K + rank)
    return dict(sorted(scores.items(), key=lambda item: -item[1]))
