# Releases and pull request testing

* A tag `vX.Y.Z` triggers `release.yml`, which writes the version into `manifest.json`
  inside `stundenplan.zip` and creates the release. The version in the repository is not
  updated by this.
* HACS cannot install a PR or branch. To test one, push a suffixed tag (`v1.1.0-rc1`) on the
  branch: it becomes a pre-release, visible in HACS with "Show beta versions".
* HACS validation needs repository topics and the brand icon.
