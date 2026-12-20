
# 各段位の初期ポイント
INITIAL_PT = {
    7: 1400,
    8: 1600,
    9: 1800,
    10: 2000,
}

# 次の段位への昇段条件
PROMOTION_PT = {
    7: 2800,
    8: 3200,
    9: 3600,
    10: 4000,
}

# 段位名と昇段先
RANK_NAMES = {
    7: "七段",
    8: "八段",
    9: "九段",
    10: "十段",
}

NEXT_RANK_NAMES = {
    7: "八段",
    8: "九段",
    9: "十段",
    10: "天鳳位",
}

# 計算モード
MODES = [
    "鳳凰卓固定",
    "特上卓固定",
    "最適選択",
]


def get_point_changes(rank, mode="鳳凰卓固定"):
    """
    着順pt変動を返す。

    戻り値：[1位, 2位, 3位]
    """

    if mode in ["鳳凰卓", "鳳凰卓固定"]:
        first = 135

    elif mode in ["特上卓", "特上卓固定"]:
        first = 105

    else:
        raise ValueError(
            f"不正な計算モードです: {mode}"
        )

    second = 0
    third = -15 * (rank + 2)

    return [first, second, third]
