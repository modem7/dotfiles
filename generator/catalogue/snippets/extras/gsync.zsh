# Switch to the default branch, pull, and delete local branches already merged into it
gsync() {
  local def branch
  git rev-parse --git-dir &>/dev/null || { echo "not a git repository"; return 1; }
  def=$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null) || {
    echo "origin/HEAD is not set (try: git remote set-head origin -a)"
    return 1
  }
  def=${def#origin/}
  git checkout "$def" && git pull --ff-only --prune || return 1
  for branch in ${(f)"$(git branch --merged "$def" --format='%(refname:short)')"}; do
    [[ "$branch" == "$def" ]] || git branch -d "$branch"
  done
}
