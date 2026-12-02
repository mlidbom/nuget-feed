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
The publisher's nuget.org job downloads that same artifact. Each of these jobs calls a reusable workflow:

```yaml
  shared-feed:
    needs: pack
    uses: mlidbom/nuget-feed/.github/workflows/publish.yml@main
    with:
      artifact: release-packages
    secrets:
      deploy-key: ${{ secrets.NUGET_FEED_DEPLOY_KEY }}

  prune:
    needs: [shared-feed, nuget-org]
    uses: mlidbom/nuget-feed/.github/workflows/prune.yml@main
    with:
      artifact: release-packages
    secrets:
      deploy-key: ${{ secrets.NUGET_FEED_DEPLOY_KEY }}
```

Pin both calls to the same feed commit when adopting a particular workflow revision. The publish job succeeds
when every version appears in the live feed's NuGet version index and its nupkg is downloadable. At that point
consumers can restore. Pruning waits for nuget.org to serve and list every version in the artifact. A timeout
leaves the packages available on the feed. Retry the failed job with the original artifact.

Sleet generates the NuGet v3 files. Pages serves the root of `gh-pages`, which always has one parentless snapshot.
A compare-and-swap push retries changes made concurrently by other publishers against the latest snapshot.
The normal Git history on `main` holds the workflow code. Each release job's summary records the UTC time it
observed all its versions available on the corresponding service.
