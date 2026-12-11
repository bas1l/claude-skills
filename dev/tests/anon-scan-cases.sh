#!/bin/sh
# Fixture cases for dev/bin/anon-scan. Run: sh dev/tests/anon-scan-cases.sh
# Needs gitleaks (found on PATH or in the winget folder). Throwaway repositories go under $TMPDIR.
# Every fake value is assembled at run time from pieces, so this file holds no real-looking secret.
# Lines that spell a blocked kind carry the marker pii-allow.

here=$(cd "$(dirname "$0")" && pwd)
scan="$here/../bin/anon-scan"
work=$(mktemp -d) || exit 2
pass=0; fail=0
git_quiet() { git "$@" >/dev/null 2>&1; }

# Fake values (pieces joined here).
awsid="AKIA""QXZ7MN3PLK2RT9WB"
rv="q8Zr4TnV""7xLm2PwK9sBd5HfJ3cYe6UaG"
drive_path="C"":/work/data/x.csv"                 # pii-allow
home_path="/ho""me/zed/project"                   # pii-allow
users_path="/Us""ers/zed/project"                 # pii-allow
unc_path='\\'"srv"'\share'                        # pii-allow
ip_a="192.168"".1.10"                             # pii-allow
ip_b="10.0"".0.7"                                 # pii-allow
ip_c="172.20"".3.4"                               # pii-allow
ip_pub="172.40"".1.1"                             # pii-allow
host_a="nas.ho""me"                               # pii-allow
host_b="box.l""an"                                # pii-allow
host_c="svc.inter""nal"                           # pii-allow
host_d="printer.loc""al"                          # pii-allow
mail_unknown="bob""@corp.test"                    # pii-allow
mail_me="me""@real-person.test"                   # pii-allow
mail_collab="carol""@lab.test"                    # pii-allow
mail_map="dave""@map.test"                        # pii-allow
mail_list="erin""@list.test"                      # pii-allow

# newrepo <name>: repository with an identity and one clean commit.
newrepo() {
    d="$work/$1"; mkdir -p "$d"; cd "$d" || exit 2
    git init -q . ; git config user.email "$mail_me"; git config user.name me
    git config core.autocrlf false
    echo base > base.txt; git add base.txt; git_quiet commit -m "chore: base"
}

# expect <case> <expected exit> <command...>  (run in the current directory)
expect() {
    name=$1; want=$2; shift 2
    out=$("$@" 2>&1); got=$?
    if [ "$got" = "$want" ]; then pass=$((pass + 1)); r=PASS; else fail=$((fail + 1)); r=FAIL; fi
    printf '%s  %-34s expected %s actual %s\n' "$r" "$name" "$want" "$got"
    last=$out
}

stage_one() {  # <file> <content>: write, stage
    mkdir -p "$(dirname "$1")"; printf '%s\n' "$2" > "$1"; git add -f -- "$1" 2>/dev/null
}
reset_stage() { git reset -q >/dev/null 2>&1; git clean -fdq -e .anonymity-allow -e .mailmap >/dev/null 2>&1; git checkout -q -- . 2>/dev/null; }

# --- staged mode, one blocked kind per case ---
newrepo kinds
expect "clean change" 0 sh -c "echo hello > ok.txt; git add ok.txt; sh '$scan' staged"
reset_stage
blocked() {  # <case> <file> <content>
    stage_one "$2" "$3"
    expect "$1" 2 sh "$scan" staged
    if [ -n "${4:-}" ]; then case $last in *"$4"*) printf '      full value in output: found\n'; fail=$((fail + 1)) ;; esac; fi
    reset_stage
}
blocked "machine path (drive)"   a.txt "p = $drive_path" "work/data"
blocked "machine path (home)"    a.txt "p = $home_path" "zed/project"
blocked "machine path (Users)"   a.txt "p = $users_path" "zed/project"
blocked "UNC path"               a.txt "p = $unc_path" "srv"
blocked "token (AWS-style)"      a.txt "token = $awsid" "$awsid"
blocked "password"               a.txt "password = \"$rv\"" "$rv"
pk_head="-----BEGIN RSA PRIVATE ""KEY-----"
pk_foot="-----END RSA PRIVATE ""KEY-----"
pk_body=$(printf '%s\n' "MIIEowIBAAKCAQEAu1SU1LfVLPHCozMxH2Mo4lgOEePzNm0tRgeLezV6ffAt0gun" "VTLw7onLRnrq0/IzW7yWR7QkrmBL7jTKEn5u+qKhbwKfBstIs+bMY2Zkp18gnTxK" "LxoS2tFczGkPLPgizskuemMghRniWaoLcyehkd3qqGElvW/VDL5AaWTg0nLVkjRo")
blocked "private key block" k.txt "$pk_head
$pk_body
$pk_foot" "MIIEow"
blocked "env file"               .env "A=1"
blocked "pem file"               cert.pem "x"
blocked "key file"               tls.key "x"
blocked "id_rsa file"            id_rsa "x"
blocked "credentials.json"       credentials.json "{}"
blocked "settings.local.json"    .claude/settings.local.json "{}"
blocked "192.168 address"        a.txt "h = $ip_a" "$ip_a"
blocked "10.x address"           a.txt "h = $ip_b" "$ip_b"
blocked "172.20 address"         a.txt "h = $ip_c" "$ip_c"
blocked ".home host"             a.txt "h = $host_a" "$host_a"
blocked ".lan host"              a.txt "h = $host_b" "$host_b"
blocked ".internal host"         a.txt "h = $host_c" "$host_c"
blocked ".local host"            a.txt "h = $host_d" "$host_d"
blocked "unknown email"          a.txt "m = $mail_unknown" "$mail_unknown"

# --- staged mode, things that pass ---
stage_one a.txt "h = $ip_pub and Path.home() and settings.local.json and Program: C:/Windows/x"   # pii-allow
expect "172.40, Path.home, settings.local" 0 sh "$scan" staged; reset_stage
touch .env.example; git add .env.example
expect "empty .env.example" 0 sh "$scan" staged; reset_stage
stage_one .env.example "A=1"
expect "non-empty .env.example" 2 sh "$scan" staged; reset_stage
stage_one a.txt "m = $mail_me and ex@example.com and a@users.noreply.github.com"
expect "git identity + placeholder emails" 0 sh "$scan" staged; reset_stage
printf 'Dave <%s>\n' "$mail_map" > .mailmap
stage_one a.txt "m = $mail_map"
expect "email in .mailmap" 0 sh "$scan" staged; reset_stage
git rm -q --cached .mailmap 2>/dev/null; rm -f .mailmap
printf '%s\n' "# allowed" "$mail_list" > .anonymity-allow
stage_one a.txt "m = $mail_list"
expect "email in .anonymity-allow" 0 sh "$scan" staged; reset_stage
printf '%s\n' "$mail_list" "path: fixtures/" "$host_a" > .anonymity-allow
stage_one fixtures/f.txt "p = $drive_path"
expect "path: entry in .anonymity-allow" 0 sh "$scan" staged; reset_stage
stage_one a.txt "h = $host_a"
expect "fragment entry (host)" 0 sh "$scan" staged; reset_stage
rm -f .anonymity-allow
stage_one a.txt "p = $drive_path # anon-allow"
expect "anon-allow marker" 0 sh "$scan" staged; reset_stage
stage_one a.txt "p = $home_path # pii-allow"
expect "pii-allow marker" 0 sh "$scan" staged; reset_stage
stage_one a.txt "token = $awsid # anon-allow"
expect "anon-allow marker on a secret" 0 sh "$scan" staged; reset_stage

# --- collaborator already on the remote ---
git init -q --bare "$work/remote.git"
newrepo collab
git remote add origin "$work/remote.git"
git branch -M main
git push -q origin main 2>/dev/null
git clone -q -b main "$work/remote.git" "$work/other" 2>/dev/null
( cd "$work/other" && git config user.email "$mail_collab" && git config user.name carol && git config core.autocrlf false && echo c > c.txt && git add c.txt && git commit -q -m "feat: c" && git push -q origin HEAD:main ) >/dev/null 2>&1
git fetch -q origin
stage_one a.txt "m = $mail_collab"
expect "author already on the remote" 0 sh "$scan" staged; reset_stage

# --- range mode ---
newrepo rng
echo "p = $drive_path" > r.txt; git add r.txt; git_quiet commit -m "feat: add r"
echo ok > s.txt; git add s.txt; git_quiet commit -m "feat: add s"
expect "range with bad commit" 2 sh "$scan" range HEAD~2..HEAD
expect "range over clean commit" 0 sh "$scan" range HEAD~1..HEAD
echo "token = $awsid" > t.txt; git add t.txt; git_quiet commit -m "feat: add t"
expect "range with secret" 2 sh "$scan" range HEAD~1..HEAD
echo more > u.txt; git add u.txt; git_quiet commit -m "docs: see $drive_path"
expect "range, path in message" 2 sh "$scan" range HEAD~1..HEAD
expect "range without argument" 2 sh "$scan" range
expect "unknown mode" 2 sh "$scan" frobnicate

# --- gitleaks missing (no PATH entry, no known folder) ---
newrepo nogl
stage_one a.txt "x = 1"
here_git=$(command -v git); git_dir=$(dirname "$here_git")
expect "gitleaks missing" 3 env PATH="$git_dir:/usr/bin:/bin" LOCALAPPDATA= HOME=/nonexistent sh "$scan" staged
case $last in *"winget install Gitleaks.Gitleaks"*) printf '      message names the install command: yes\n' ;; *) printf '      message names the install command: NO\n'; fail=$((fail + 1)) ;; esac
reset_stage
expect "nothing staged, gitleaks missing" 0 env PATH="$git_dir:/usr/bin:/bin" LOCALAPPDATA= HOME=/nonexistent sh "$scan" staged

# --- gitleaks failure blocks (fail closed); report path independent of path conversion ---
newrepo glfail
stage_one a.txt "x = 1"
mkdir -p "$work/fakebin"; printf '#!/bin/sh\nexit 1\n' > "$work/fakebin/gitleaks"; chmod +x "$work/fakebin/gitleaks"
expect "gitleaks fails -> blocked" 2 env PATH="$work/fakebin:$PATH" sh "$scan" staged
reset_stage
stage_one a.txt "token = $awsid"
expect "secret, MSYS_NO_PATHCONV=1, TMPDIR=/tmp" 2 env MSYS_NO_PATHCONV=1 TMPDIR=/tmp sh "$scan" staged
reset_stage

# --- hook mode ---
newrepo hk
json() { printf '{"tool_name":"%s","tool_input":{"command":"%s"}}' "$1" "$2"; }
hook() { json "$1" "$2" | sh "$scan" hook; }
expect "hook: git status ignored" 0 hook Bash "git status"
expect "hook: non-git command" 0 hook PowerShell "Get-ChildItem"
stage_one a.txt "token = $awsid"
expect "hook: commit, dirty (Bash)" 2 hook Bash "git commit -m x"
expect "hook: commit, dirty (PowerShell)" 2 hook PowerShell "git commit -m x"
expect "hook: git status stays 0, dirty" 0 hook Bash "git status"
reset_stage
printf '%s\n' "token = $awsid" > b.txt
expect "hook: add && commit, unstaged" 2 hook Bash "git add b.txt && git commit -m y"
expect "hook: add; commit (PowerShell)" 2 hook PowerShell "git add .; git commit -m y"
expect "hook: commit without add, untracked" 0 hook Bash "git commit -m y"
echo "token = $awsid" >> base.txt
expect "hook: commit -a, modified tracked" 2 hook Bash "git commit -am y"
expect "hook: commit, unstaged only" 0 hook Bash "git commit -m y"
git checkout -q -- base.txt; rm -f b.txt
echo ok > c.txt; git add c.txt
expect "hook: clean commit" 0 hook Bash "git commit -m y"
reset_stage
stage_one a.txt "token = $awsid"
expect "hook: git -C <repo> commit" 2 sh -c "cd '$work' && printf '%s' '{\"tool_input\":{\"command\":\"git -C $work/hk commit -m y\"}}' | sh '$scan' hook"
reset_stage
# push
newrepo pu
git remote add origin "$work/remote.git"
echo "p = $drive_path" > p.txt; git add p.txt; git_quiet commit -m "feat: p"
expect "hook: push with bad unpushed commit" 2 hook Bash "git push origin HEAD"
expect "hook: commit with clean index" 0 hook Bash "git commit -m z"

# --- installer ---
newrepo inst
expect "install" 0 sh "$scan" install
expect "install again (hook exists)" 1 sh "$scan" install
stage_one a.txt "token = $awsid"
expect "plain git commit blocked" 1 git commit -m "feat: x"
reset_stage
echo fine > f.txt; git add f.txt
expect "plain git commit clean" 0 git commit -q -m "feat: f"
expect "uninstall" 0 sh "$scan" uninstall
[ ! -e "$(git rev-parse --git-path hooks)/pre-commit" ] && echo "PASS  hooks removed" && pass=$((pass + 1)) || { echo "FAIL  hooks removed"; fail=$((fail + 1)); }
newrepo hp
git config core.hooksPath .myhooks
expect "install refused: core.hooksPath" 1 sh "$scan" install
newrepo gh
mkdir .githooks
expect "install refused: .githooks/" 1 sh "$scan" install
skills_root=$(git -C "$here" rev-parse --show-toplevel 2>/dev/null)
if [ -n "$skills_root" ] && [ -n "$(git -C "$skills_root" config --get core.hooksPath)" ]; then
    ( cd "$skills_root" && expect "install refused: skills repository" 1 sh "$scan" install )
fi

# --- timing of a clean commit scan ---
newrepo tm
echo ok > ok.txt; git add ok.txt
s=$(date +%s%N 2>/dev/null)
json Bash "git commit -m x" | sh "$scan" hook
e=$(date +%s%N 2>/dev/null)
case $s in *N*|"") echo "timing: date has no nanoseconds here" ;; *) echo "timing: clean commit hook $(( (e - s) / 1000000 )) ms" ;; esac
s=$(date +%s%N); json Bash "git status" | sh "$scan" hook; e=$(date +%s%N)
case $s in *N*|"") ;; *) echo "timing: git status hook $(( (e - s) / 1000000 )) ms" ;; esac

echo "passed $pass, failed $fail"
rm -rf "$work"
[ "$fail" -eq 0 ]
