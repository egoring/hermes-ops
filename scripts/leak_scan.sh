#!/bin/sh
# 공개 저장소 누출 점검 — pre-commit 훅이 부른다. 막을 게 있으면 exit 1.
#   1) gitleaks: 알려진 키·토큰 모양 (스테이징된 변경만)
#   2) 로컬 목록(scripts/*_local.txt, git 무시): 실명·내부 이름 등 글자 그대로 (첫 번째 탭 앞 필드)
#   3) 모양 규칙: 카드 id, 17~20자리 ID, 키 접두어+8자 이상
# 수동 실행: sh scripts/leak_scan.sh   (스테이징된 추가 줄만 검사)
set -u
cd "$(git rev-parse --show-toplevel)" || exit 1
rc=0

# 1) gitleaks (값은 가려서 출력)
if command -v gitleaks >/dev/null 2>&1; then
  gitleaks git --pre-commit --staged --redact --no-banner --log-level warn . || { echo "✗ gitleaks가 키 모양을 찾았어요"; rc=1; }
else
  echo "✗ gitleaks 없음 (brew install gitleaks)"; rc=1
fi

# 스테이징된 추가 줄만 (파일 헤더 제외)
added=$(git diff --cached -U0 --no-color | grep '^+' | grep -v '^+++')
[ -z "$added" ] && exit $rc

# 2) 로컬 목록 — 글자 그대로(-F)
pat=$(mktemp "${TMPDIR:-/tmp}/leakpat.XXXXXX")
trap 'rm -f "$pat"' EXIT
for f in scripts/pii_local.txt scripts/public_subs_local.txt scripts/redact_local.txt; do
  [ -f "$f" ] && cut -f1 "$f" | grep -v '^[[:space:]]*$' >> "$pat"
done
if [ -s "$pat" ]; then
  n=$(printf '%s\n' "$added" | grep -cFf "$pat")
  [ "$n" -gt 0 ] && { echo "✗ 로컬 목록 단어가 추가 줄 ${n}개에 있어요 (git diff --cached로 확인)"; rc=1; }
else
  echo "✗ 로컬 목록 파일이 없어요 — 점검 불가"; rc=1
fi

# 3) 모양 규칙
n=$(printf '%s\n' "$added" | grep -cE '(^|[^0-9a-z_])t_[0-9a-f]{8}([^0-9a-f]|$)|(^|[^0-9])[0-9]{17,20}([^0-9]|$)|(sk-ant-[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{8,}|github_pat_[A-Za-z0-9_]{8,})')
[ "$n" -gt 0 ] && { echo "✗ 카드 id·긴 ID·키 모양이 추가 줄 ${n}개에 있어요"; rc=1; }

[ $rc -eq 0 ] && echo "✓ 누출 점검 통과"
exit $rc
