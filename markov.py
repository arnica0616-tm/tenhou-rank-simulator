
import numpy as np

from scipy.sparse import (
    lil_matrix,
    identity,
    diags,
)
from scipy.sparse.linalg import spsolve

from rank_rules import (
    PROMOTION_PT,
    get_point_changes,
)


# ==================================================
# 基本設定
# ==================================================

PT_STEP = 5

TOLERANCE = 1e-10

MAX_ITERATIONS = 10000


# ==================================================
# 確率の検証
# ==================================================

def validate_probabilities(probabilities):
    """
    着順確率の検証。
    """

    if len(probabilities) != 3:
        raise ValueError(
            "着順確率は1位・2位・3位の3つが必要です"
        )

    if any(
        p < 0 or p > 1
        for p in probabilities
    ):
        raise ValueError(
            "着順確率は0～1の範囲で指定してください"
        )

    if not np.isclose(
        sum(probabilities),
        1.0,
    ):
        raise ValueError(
            "着順確率の合計は100%である必要があります"
        )


# ==================================================
# 遷移行列の作成
# ==================================================

def build_transition(rank, probabilities, mode):
    """
    指定した段位・卓の遷移行列を作成する。

    戻り値：
        Q：通常状態間の遷移確率
        r：即時昇段確率
    """

    max_pt = PROMOTION_PT[rank]

    n = max_pt // PT_STEP

    changes = get_point_changes(
        rank,
        mode,
    )

    if any(
        change % PT_STEP != 0
        for change in changes
    ):
        raise ValueError(
            "着順pt変動は5の倍数である必要があります"
        )

    Q = lil_matrix(
        (n, n),
        dtype=float,
    )

    r = np.zeros(n)

    for i in range(n):

        pt = i * PT_STEP

        for result, probability in enumerate(probabilities):

            if probability <= 0:
                continue

            new_pt = pt + changes[result]

            # --------------------------------------
            # 降段：失敗
            # --------------------------------------

            if new_pt < 0:
                continue

            # --------------------------------------
            # 昇段：成功
            # --------------------------------------

            if new_pt >= max_pt:

                r[i] += probability

                continue

            # --------------------------------------
            # 通常状態への遷移
            # --------------------------------------

            j = new_pt // PT_STEP

            Q[i, j] += probability

    return Q.tocsr(), r


# ==================================================
# 昇段確率・期待対局数の計算
# ==================================================

def solve_policy(Q, r):
    """
    固定された方策について昇段確率と
    昇段成功時の期待対局数を計算する。

    h = Qh + r

    g = Qg + h

    E[対局数 | 昇段成功] = g / h
    """

    n = len(r)

    A = (
        identity(n, format="csc")
        - Q.tocsc()
    )

    # ----------------------------------------------
    # 昇段確率
    # ----------------------------------------------

    h = spsolve(A, r)

    h = np.asarray(h, dtype=float)

    h = np.clip(
        h,
        0.0,
        1.0,
    )

    # ----------------------------------------------
    # 昇段成功時の期待対局数
    # ----------------------------------------------

    g = spsolve(A, h)

    g = np.asarray(g, dtype=float)

    # ----------------------------------------------
    # 結果
    # ----------------------------------------------

    expected_games = np.full(
        n,
        np.nan,
    )

    valid = h > 1e-12

    expected_games[valid] = (
        g[valid] / h[valid]
    )

    return h, expected_games


# ==================================================
# 通常モードの計算
# ==================================================

def calculate_rank(
    rank,
    probabilities,
    mode="鳳凰卓固定",
):
    """
    指定段位の各ptにおける昇段確率を計算する。

    鳳凰卓固定・特上卓固定用。
    """

    validate_probabilities(
        probabilities
    )

    max_pt = PROMOTION_PT[rank]

    if max_pt % PT_STEP != 0:
        raise ValueError(
            "昇段条件ptは5の倍数である必要があります"
        )

    n = max_pt // PT_STEP

    # ----------------------------------------------
    # 1位率が0なら昇段不可能
    # ----------------------------------------------

    if probabilities[0] <= 0:

        return [
            {
                "pt": i * PT_STEP,
                "promotion_probability": 0.0,
                "expected_games_if_promoted": float("nan"),
                "selected_mode": mode,
            }
            for i in range(n)
        ]

    # ----------------------------------------------
    # 遷移行列
    # ----------------------------------------------

    Q, r = build_transition(
        rank,
        probabilities,
        mode,
    )

    # ----------------------------------------------
    # 計算
    # ----------------------------------------------

    h, expected_games = solve_policy(
        Q,
        r,
    )

    # ----------------------------------------------
    # 結果作成
    # ----------------------------------------------

    results = []

    for i in range(n):

        results.append({
            "pt": i * PT_STEP,
            "promotion_probability": float(h[i]),
            "expected_games_if_promoted":
                float(expected_games[i]),
            "selected_mode": mode,
        })

    return results


# ==================================================
# 最適選択モード
# ==================================================

def calculate_rank_optimal(
    rank,
    phoenix_probabilities,
    tokutou_probabilities,
):
    """
    各ptで鳳凰卓・特上卓を自由に選択できる場合の
    最適昇段確率を計算する。

    マルコフ決定過程の方策反復法を使用。

    方策：
        0 = 鳳凰卓
        1 = 特上卓

    同じ昇段確率の場合は現在の方策を維持する。
    """

    validate_probabilities(
        phoenix_probabilities
    )

    validate_probabilities(
        tokutou_probabilities
    )

    max_pt = PROMOTION_PT[rank]

    n = max_pt // PT_STEP

    # ----------------------------------------------
    # 両卓とも1位率が0なら昇段不可能
    # ----------------------------------------------

    if (
        phoenix_probabilities[0] <= 0
        and tokutou_probabilities[0] <= 0
    ):

        return [
            {
                "pt": i * PT_STEP,
                "promotion_probability": 0.0,
                "expected_games_if_promoted": float("nan"),
                "selected_mode": "鳳凰卓",
            }
            for i in range(n)
        ]

    # ----------------------------------------------
    # 各卓の遷移行列を作成
    # ----------------------------------------------

    Q_phoenix, r_phoenix = build_transition(
        rank,
        phoenix_probabilities,
        "鳳凰卓",
    )

    Q_tokutou, r_tokutou = build_transition(
        rank,
        tokutou_probabilities,
        "特上卓",
    )

    # ----------------------------------------------
    # 初期方策
    # ----------------------------------------------

    # 鳳凰卓に1位率があれば鳳凰卓から開始
    if phoenix_probabilities[0] > 0:

        policy = np.zeros(
            n,
            dtype=int,
        )

    else:

        policy = np.ones(
            n,
            dtype=int,
        )

    # ----------------------------------------------
    # 方策反復
    # ----------------------------------------------

    for iteration in range(MAX_ITERATIONS):

        # ==========================================
        # 1. 現在の方策を評価
        # ==========================================

        mask_phoenix = (
            policy == 0
        ).astype(float)

        mask_tokutou = (
            policy == 1
        ).astype(float)

        Q = (
            diags(mask_phoenix) @ Q_phoenix
            + diags(mask_tokutou) @ Q_tokutou
        ).tocsr()

        r = (
            mask_phoenix * r_phoenix
            + mask_tokutou * r_tokutou
        )

        h, _ = solve_policy(
            Q,
            r,
        )

        # ==========================================
        # 2. 各卓を選択した場合の昇段確率
        # ==========================================

        value_phoenix = (
            r_phoenix
            + Q_phoenix @ h
        )

        value_tokutou = (
            r_tokutou
            + Q_tokutou @ h
        )

        # ==========================================
        # 3. 方策改善
        # ==========================================

        # 現在の方策を維持する
        new_policy = policy.copy()

        # ------------------------------------------
        # 鳳凰卓 → 特上卓
        # ------------------------------------------

        switch_to_tokutou = (
            (policy == 0)
            &
            (
                value_tokutou
                > value_phoenix + TOLERANCE
            )
        )

        # ------------------------------------------
        # 特上卓 → 鳳凰卓
        # ------------------------------------------

        switch_to_phoenix = (
            (policy == 1)
            &
            (
                value_phoenix
                > value_tokutou + TOLERANCE
            )
        )

        new_policy[switch_to_tokutou] = 1

        new_policy[switch_to_phoenix] = 0

        # ==========================================
        # 4. 収束判定
        # ==========================================

        if np.array_equal(
            new_policy,
            policy,
        ):

            break

        policy = new_policy

    else:

        raise RuntimeError(
            f"方策反復が収束しませんでした。"
            f"最大反復回数：{MAX_ITERATIONS}"
        )

    # ==================================================
    # 最終方策の評価
    # ==================================================

    mask_phoenix = (
        policy == 0
    ).astype(float)

    mask_tokutou = (
        policy == 1
    ).astype(float)

    Q = (
        diags(mask_phoenix) @ Q_phoenix
        + diags(mask_tokutou) @ Q_tokutou
    ).tocsr()

    r = (
        mask_phoenix * r_phoenix
        + mask_tokutou * r_tokutou
    )

    h, expected_games = solve_policy(
        Q,
        r,
    )

    # ==================================================
    # 結果作成
    # ==================================================

    results = []

    for i in range(n):

        selected_mode = (
            "鳳凰卓"
            if policy[i] == 0
            else "特上卓"
        )

        results.append({
            "pt": i * PT_STEP,
            "promotion_probability": float(h[i]),
            "expected_games_if_promoted":
                float(expected_games[i]),
            "selected_mode": selected_mode,
        })

    return results


# ==================================================
# 全段位の計算
# ==================================================

def calculate_all(
    phoenix_probabilities,
    tokutou_probabilities=None,
    mode="鳳凰卓固定",
):
    """
    七段・八段・九段・十段をまとめて計算する。

    mode:
        鳳凰卓固定
        特上卓固定
        最適選択
    """

    validate_probabilities(
        phoenix_probabilities
    )

    if tokutou_probabilities is None:

        tokutou_probabilities = (
            phoenix_probabilities
        )

    validate_probabilities(
        tokutou_probabilities
    )

    results = {}

    for rank in [7, 8, 9, 10]:

        # ------------------------------------------
        # 鳳凰卓固定
        # ------------------------------------------

        if mode == "鳳凰卓固定":

            results[rank] = calculate_rank(
                rank,
                phoenix_probabilities,
                "鳳凰卓",
            )

        # ------------------------------------------
        # 特上卓固定
        # ------------------------------------------

        elif mode == "特上卓固定":

            results[rank] = calculate_rank(
                rank,
                tokutou_probabilities,
                "特上卓",
            )

        # ------------------------------------------
        # 最適選択
        # ------------------------------------------

        elif mode == "最適選択":

            results[rank] = calculate_rank_optimal(
                rank,
                phoenix_probabilities,
                tokutou_probabilities,
            )

        else:

            raise ValueError(
                f"不正な計算モードです: {mode}"
            )

    return results
