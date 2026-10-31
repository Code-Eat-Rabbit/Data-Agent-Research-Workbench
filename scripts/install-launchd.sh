#!/usr/bin/env bash
# 安装每日 10:30 的流水线定时任务。可重复执行（先卸载旧任务）。
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
LABEL="com.dataagent.research"
UID_="$(id -u)"
PLIST_SRC="$REPO/scripts/${LABEL}.plist.template"
PLIST_DST="$HOME/Library/LaunchAgents/${LABEL}.plist"

UV="$(command -v uv)" || { echo "错误：未找到 uv" >&2; exit 1; }
mkdir -p "$HOME/Library/LaunchAgents" "$REPO/pipeline/logs"

sed -e "s|__UV__|${UV}|g" -e "s|__REPO__|${REPO}|g" "$PLIST_SRC" > "${PLIST_DST}"

launchctl bootout "gui/${UID_}/${LABEL}" 2>/dev/null || true
launchctl bootstrap "gui/${UID_}" "${PLIST_DST}"
echo "已安装：${PLIST_DST}（每日 10:30 触发）"
echo "手动触发验证：launchctl kickstart gui/${UID_}/${LABEL}"
