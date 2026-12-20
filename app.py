
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from markov import calculate_all

from rank_rules import (
    INITIAL_PT,
    PROMOTION_PT,
    RANK_NAMES,
    NEXT_RANK_NAMES,
    MODES,
    get_point_changes,
)


# ==================================================
# ページ設定
# ==================================================

st.set_page_config(
    page_title="天鳳昇段確率シミュレーター",
    layout="wide",
)

st.title("天鳳 昇段確率シミュレーター")

st.write(
    "七段から天鳳位までの昇段確率を、"
    "マルコフ連鎖・マルコフ決定過程によって計算します。"
)

st.info(
    "降段した時点で失敗、昇段した時点で成功とします。"
    "ptは5pt刻みで計算します。"
    "最適選択モードでは現在ptに応じて打つ卓を選択します。"
)


# ==================================================
# セッション状態
# ==================================================

if "results" not in st.session_state:
    st.session_state.results = None

if "calculated_counts" not in st.session_state:
    st.session_state.calculated_counts = None

if "calculated_mode" not in st.session_state:
    st.session_state.calculated_mode = None

if "history" not in st.session_state:
    st.session_state.history = []


# ==================================================
# 計算モード
# ==================================================

st.header("1. 計算モード")

mode = st.radio(
    "計算方式を選択してください",
    options=MODES,
    horizontal=True,
)

if mode == "鳳凰卓固定":

    st.caption(
        "鳳凰卓の着順分布・ポイント配分で計算します。"
    )

elif mode == "特上卓固定":

    st.caption(
        "特上卓の着順分布・ポイント配分で計算します。"
    )

else:

    st.caption(
        "現在ptごとに昇段確率が高くなる卓を選択します。"
        "将来のptでの卓選択も考慮します。"
    )


# ==================================================
# 着順回数入力
# ==================================================

st.header("2. 着順回数の入力")

st.write(
    "鳳凰卓・特上卓それぞれの着順回数を入力してください。"
)

col_phoenix, col_tokutou = st.columns(2)


def input_rank_counts(column, title, key_prefix):

    with column:

        st.subheader(title)

        c1, c2, c3 = st.columns(3)

        with c1:
            first_count = st.number_input(
                "1位回数",
                min_value=0,
                value=400,
                step=1,
                key=f"{key_prefix}_first",
            )

        with c2:
            second_count = st.number_input(
                "2位回数",
                min_value=0,
                value=350,
                step=1,
                key=f"{key_prefix}_second",
            )

        with c3:
            third_count = st.number_input(
                "3位回数",
                min_value=0,
                value=250,
                step=1,
                key=f"{key_prefix}_third",
            )

        total = (
            first_count
            + second_count
            + third_count
        )

        st.write(
            f"**総対局数：{total:,}回**"
        )

        if total > 0:

            probabilities = [
                first_count / total,
                second_count / total,
                third_count / total,
            ]

            average_rank = (
                first_count
                + second_count * 2
                + third_count * 3
            ) / total

            if third_count > 0:

                coefficient = (
                    9 if title == "鳳凰卓" else 7
                )

                stability_rank = (
                    probabilities[0]
                    / probabilities[2]
                    * coefficient
                    - 2
                )

            else:
                stability_rank = None

            rate_col1, rate_col2, rate_col3 = (
                st.columns(3)
            )

            with rate_col1:
                st.metric(
                    "1位率",
                    f"{probabilities[0] * 100:.2f}%",
                )

            with rate_col2:
                st.metric(
                    "2位率",
                    f"{probabilities[1] * 100:.2f}%",
                )

            with rate_col3:
                st.metric(
                    "3位率",
                    f"{probabilities[2] * 100:.2f}%",
                )

            info_col1, info_col2 = st.columns(2)

            with info_col1:
                st.metric(
                    "平均着順",
                    f"{average_rank:.3f}",
                )

            with info_col2:
                st.metric(
                    "安定段位",
                    (
                        f"{stability_rank:.2f}"
                        if stability_rank is not None
                        else "算出不可"
                    ),
                )

        else:

            probabilities = [0, 0, 0]
            average_rank = None
            stability_rank = None

            st.warning(
                "対局回数を1回以上入力してください。"
            )

        return {
            "1位": first_count,
            "2位": second_count,
            "3位": third_count,
            "合計": total,
            "probabilities": probabilities,
        }


phoenix_counts = input_rank_counts(
    col_phoenix,
    "鳳凰卓",
    "phoenix",
)

tokutou_counts = input_rank_counts(
    col_tokutou,
    "特上卓",
    "tokutou",
)


# ==================================================
# 計算ボタン・履歴クリア
# ==================================================

st.header("3. 計算")

col_calc, col_clear = st.columns([3, 1])

with col_calc:

    calculate_button = st.button(
        "計算する",
        type="primary",
        use_container_width=True,
    )

with col_clear:

    clear_button = st.button(
        "履歴クリア",
        use_container_width=True,
    )


# ==================================================
# 履歴クリア
# ==================================================

if clear_button:

    st.session_state.history = []

    st.success(
        "過去の比較履歴を削除しました。"
    )


# ==================================================
# 新しい計算
# ==================================================

if calculate_button:

    if (
        phoenix_counts["合計"] == 0
        or tokutou_counts["合計"] == 0
    ):

        st.error(
            "鳳凰卓・特上卓の両方について、"
            "対局回数を1回以上入力してください。"
        )

    else:

        phoenix_probabilities = (
            phoenix_counts["probabilities"]
        )

        tokutou_probabilities = (
            tokutou_counts["probabilities"]
        )

        with st.spinner("計算中..."):

            # ------------------------------------------
            # 現在の計算結果を履歴に保存
            # ------------------------------------------

            if st.session_state.results is not None:

                st.session_state.history.append({
                    "results": st.session_state.results,
                    "counts": st.session_state.calculated_counts,
                    "mode": st.session_state.calculated_mode,
                })

                st.session_state.history = (
                    st.session_state.history[-10:]
                )

            # ------------------------------------------
            # 新しい計算
            # ------------------------------------------

            st.session_state.results = calculate_all(
                phoenix_probabilities,
                tokutou_probabilities,
                mode=mode,
            )

            st.session_state.calculated_counts = {
                "鳳凰卓": {
                    k: phoenix_counts[k]
                    for k in ["1位", "2位", "3位", "合計"]
                },
                "特上卓": {
                    k: tokutou_counts[k]
                    for k in ["1位", "2位", "3位", "合計"]
                },
            }

            st.session_state.calculated_mode = mode

        st.success(
            f"{mode}の計算が完了しました。"
        )


# ==================================================
# 結果表示
# ==================================================

if st.session_state.results is not None:

    results = st.session_state.results

    current_counts = (
        st.session_state.calculated_counts
    )

    current_mode = (
        st.session_state.calculated_mode
    )

    st.caption(
        f"現在の計算モード：{current_mode}"
    )

    st.caption(
        f"保存中の過去履歴："
        f"{len(st.session_state.history)} / 10回"
    )


    # ==================================================
    # 初期ptからの昇段確率
    # ==================================================

    st.header("4. 初期ptからの昇段確率")

    summary = []

    for rank in [7, 8, 9, 10]:

        df = pd.DataFrame(
            results[rank]
        )

        initial_pt = INITIAL_PT[rank]

        initial_result = df.loc[
            df["pt"] == initial_pt
        ].iloc[0]

        summary.append({
            "段位": RANK_NAMES[rank],
            "昇段先": NEXT_RANK_NAMES[rank],
            "初期pt": initial_pt,
            "昇段条件": PROMOTION_PT[rank],
            "最初に選ぶ卓":
                initial_result["selected_mode"],
            "昇段確率（%）":
                initial_result["promotion_probability"] * 100,
            "昇段成功時の期待対局数":
                initial_result["expected_games_if_promoted"],
        })

    summary_df = pd.DataFrame(summary)

    st.dataframe(
        summary_df,
        use_container_width=True,
        hide_index=True,
    )


    # ==================================================
    # pt別の昇段確率・最適な卓
    # ==================================================

    st.header("5. pt別の昇段確率・最適な卓")

    history_colors = [
        "#E69F00",
        "#009E73",
        "#CC79A7",
        "#D55E00",
        "#56B4E9",
        "#9467BD",
        "#8C564B",
        "#17BECF",
        "#7F7F7F",
        "#BCBD22",
    ]

    for rank in [7, 8, 9, 10]:

        rank_name = RANK_NAMES[rank]
        next_rank_name = NEXT_RANK_NAMES[rank]

        initial_pt = INITIAL_PT[rank]
        promotion_pt = PROMOTION_PT[rank]

        df = pd.DataFrame(
            results[rank]
        )

        df["昇段確率（%）"] = (
            df["promotion_probability"] * 100
        )

        # 昇段条件ptのデータを追加
        df = pd.concat(
            [
                df,
                pd.DataFrame([{
                    "pt": promotion_pt,
                    "promotion_probability": 1.0,
                    "昇段確率（%）": 100.0,
                    "selected_mode": "昇段成功",
                }]),
            ],
            ignore_index=True,
        )

        df = df.sort_values("pt")

        st.subheader(
            f"{rank_name} → {next_rank_name}"
        )

        # ------------------------------------------
        # 昇段確率グラフ
        # ------------------------------------------

        fig = go.Figure()

        # 過去履歴
        for i, history_item in enumerate(
            st.session_state.history
        ):

            previous_df = pd.DataFrame(
                history_item["results"][rank]
            )

            previous_df["昇段確率（%）"] = (
                previous_df["promotion_probability"] * 100
            )

            previous_df = pd.concat(
                [
                    previous_df,
                    pd.DataFrame([{
                        "pt": promotion_pt,
                        "昇段確率（%）": 100.0,
                    }]),
                ],
                ignore_index=True,
            )

            previous_df = previous_df.sort_values("pt")

            previous_mode = history_item["mode"]

            previous_counts = history_item["counts"]

            fig.add_trace(
                go.Scatter(
                    x=previous_df["pt"],
                    y=previous_df["昇段確率（%）"],
                    mode="lines",
                    name=(
                        f"過去{i + 1}回前：{previous_mode}"
                    ),
                    line=dict(
                        width=1.5,
                        color=history_colors[
                            i % len(history_colors)
                        ],
                        dash="dash",
                    ),
                    opacity=0.7,
                    hovertemplate=(
                        "現在pt：%{x}<br>"
                        "昇段確率：%{y:.2f}%"
                        "<extra></extra>"
                    ),
                )
            )

        # 今回の計算
        fig.add_trace(
            go.Scatter(
                x=df["pt"],
                y=df["昇段確率（%）"],
                mode="lines",
                name=f"今回：{current_mode}",
                line=dict(
                    width=3,
                    color="blue",
                ),
                hovertemplate=(
                    "現在pt：%{x}<br>"
                    "昇段確率：%{y:.2f}%"
                    "<extra></extra>"
                ),
            )
        )

        fig.add_vline(
            x=initial_pt,
            line_dash="dash",
            line_color="red",
            annotation_text=f"初期pt：{initial_pt}",
            annotation_position="top",
        )

        fig.update_layout(
            title=f"{rank_name} → {next_rank_name}",
            xaxis_title="現在pt",
            yaxis_title="昇段確率（%）",
            yaxis=dict(
                range=[0, 100],
                dtick=10,
                ticksuffix="%",
                showgrid=True,
                gridcolor="lightgray",
            ),
            xaxis=dict(
                range=[0, promotion_pt],
                dtick=200,
                showgrid=True,
                gridcolor="lightgray",
            ),
            hovermode="x unified",
            height=500,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="left",
                x=0,
                font=dict(size=10),
            ),
        )

        fig.add_shape(
            type="rect",
            x0=0,
            y0=0,
            x1=promotion_pt,
            y1=100,
            xref="x",
            yref="y",
            line=dict(
                color="black",
                width=1,
            ),
            fillcolor="rgba(0,0,0,0)",
        )

        st.plotly_chart(
            fig,
            use_container_width=True,
        )

        # ------------------------------------------
        # 最適な卓のグラフ
        # ------------------------------------------

        if current_mode == "最適選択":

            policy_df = pd.DataFrame(
                results[rank]
            )

            policy_df["卓コード"] = (
                policy_df["selected_mode"].map({
                    "鳳凰卓": 1,
                    "特上卓": 0,
                })
            )

            policy_fig = go.Figure()

            policy_fig.add_trace(
                go.Scatter(
                    x=policy_df["pt"],
                    y=policy_df["卓コード"],
                    mode="lines",
                    name="推奨する卓",
                    line=dict(
                        shape="hv",
                        width=2,
                        color="blue",
                    ),
                    hovertemplate=(
                        "現在pt：%{x}<br>"
                        "推奨する卓：%{customdata}"
                        "<extra></extra>"
                    ),
                    customdata=policy_df["selected_mode"],
                )
            )

            policy_fig.update_layout(
                title=f"{rank_name}：pt別の推奨卓",
                xaxis_title="現在pt",
                yaxis=dict(
                    tickmode="array",
                    tickvals=[0, 1],
                    ticktext=["特上卓", "鳳凰卓"],
                    range=[-0.3, 1.3],
                    showgrid=True,
                ),
                xaxis=dict(
                    range=[0, promotion_pt],
                    dtick=200,
                    showgrid=True,
                ),
                height=250,
                showlegend=False,
            )

            st.plotly_chart(
                policy_fig,
                use_container_width=True,
            )

            # --------------------------------------
            # 推奨卓の切り替わりポイント
            # --------------------------------------

            policy_changes = []

            previous_mode = None

            for row in results[rank]:

                if row["selected_mode"] != previous_mode:

                    policy_changes.append({
                        "現在pt": row["pt"],
                        "推奨する卓": row["selected_mode"],
                    })

                    previous_mode = row["selected_mode"]

            st.caption("推奨卓の切り替わりポイント")

            st.dataframe(
                pd.DataFrame(policy_changes),
                use_container_width=True,
                hide_index=True,
            )


    # ==================================================
    # pt別の詳細結果
    # ==================================================

    st.header("6. pt別の詳細結果")

    for rank in [7, 8, 9, 10]:

        st.subheader(
            f"{RANK_NAMES[rank]} → {NEXT_RANK_NAMES[rank]}"
        )

        st.caption(
            f"初期pt：{INITIAL_PT[rank]}pt / "
            f"昇段条件：{PROMOTION_PT[rank]}pt"
        )

        df = pd.DataFrame(
            results[rank]
        )

        display_df = df.copy()

        display_df["promotion_probability"] *= 100

        display_df = display_df.rename(
            columns={
                "pt": "現在pt",
                "promotion_probability": "昇段確率（%）",
                "expected_games_if_promoted":
                    "昇段成功時の期待対局数",
                "selected_mode": "推奨する卓",
            }
        )

        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True,
            height=400,
        )


    # ==================================================
    # CSVダウンロード
    # ==================================================

    st.header("7. CSVダウンロード")

    all_data = []

    for rank in [7, 8, 9, 10]:

        for row in results[rank]:

            all_data.append({
                "計算モード": current_mode,
                "段位": RANK_NAMES[rank],
                "昇段先": NEXT_RANK_NAMES[rank],
                "初期pt": INITIAL_PT[rank],
                "現在pt": row["pt"],
                "昇段条件pt": PROMOTION_PT[rank],
                "推奨する卓": row["selected_mode"],
                "昇段確率":
                    row["promotion_probability"],
                "昇段成功時の期待対局数":
                    row["expected_games_if_promoted"],
            })

    csv_df = pd.DataFrame(all_data)

    csv = csv_df.to_csv(
        index=False,
        encoding="utf-8-sig",
    )

    st.download_button(
        label="CSVをダウンロード",
        data=csv,
        file_name=(
            f"tenhou_promotion_probability_{current_mode}.csv"
        ),
        mime="text/csv",
    )

else:

    st.info(
        "着順回数を入力して「計算する」を押してください。"
    )
