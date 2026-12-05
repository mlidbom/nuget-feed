# Lidbom Solutions NuGet feed

Package releases from participating repositories are available here while nuget.org validates and indexes them.
Add this source beside nuget.org in the NuGet.Config used by both your developers and CI.

```xml
<add key="lidbom-releases" value="https://nuget.deskmancer.com/index.json" />
```

With package source mapping, give both sources the same ID patterns for participating packages. If nuget.org has
only a wildcard, an explicit prefix on the shared feed takes precedence and breaks restores after pruning.

```xml
<packageSourceMapping>
  <packageSource key="lidbom-releases">
    <package pattern="Compze.*" />
    <package pattern="Mavalonia*" />
  </packageSource>
  <packageSource key="nuget.org">
    <package pattern="Compze.*" />
    <package pattern="Mavalonia*" />
    <package pattern="*" />
  </packageSource>
</packageSourceMapping>
```

Use the actual source keys and package IDs in your configuration. Keep any existing mappings.

For an immediate upgrade, run `dotnet restore --no-http-cache`. NuGet may reuse an earlier HTTP version index
for about 30 minutes. Pages also caches responses at its edge. The publishing job checks the public index and
restores from the shared feed with an empty packages folder before reporting that consumers can upgrade.

## Publishing from a repository

Give the publishing repository its own write-enabled deploy key on this repository. Store its private half as that
publisher's Actions secret `NUGET_FEED_DEPLOY_KEY`. Upload the release's nupkgs at the root of an Actions artifact.
The publisher's nuget.org job downloads that same artifact. The shared feed job calls a reusable workflow:

```yaml
  shared-feed:
    needs: pack
    uses: mlidbom/nuget-feed/.github/workflows/publish.yml@main
    with:
      artifact: release-packages
    secrets:
      deploy-key: ${{ secrets.NUGET_FEED_DEPLOY_KEY }}
```

Pin the call to a feed commit when adopting a particular workflow revision. The publish job succeeds when every
version appears in the live feed's NuGet version index and its nupkg is downloadable. At that point consumers can
restore. Its summary records the UTC time it observed that. A publisher does nothing to remove its versions later.

## Pruning

The scheduled workflow `prune.yml` runs daily here and covers every package in the feed, whoever published it. It
deletes each version that nuget.org has listed for a week, by nuget.org's publish time, and whose nupkg nuget.org
serves. The week gives every nuget.org CDN edge time to serve the new version list, so no consumer finds a version
on neither feed. A version nuget.org doesn't list and serve a day after it entered this feed fails the run, which
names it: publish it to nuget.org, or delete it from this feed. Started by hand, the workflow defaults to a dry run
that reports what it would delete.

GitHub disables the scheduled workflows of a public repository after 60 days without activity. Enable it again in
the Actions tab if that happens.

Sleet generates the NuGet v3 files. Pages serves the root of `gh-pages`, which always has one parentless snapshot.
A compare-and-swap push retries changes made concurrently by other publishers against the latest snapshot.
The normal Git history on `main` holds the workflow code.
