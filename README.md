# Lidbom Solutions NuGet feed

Package releases from participating repositories are available here within minutes of their publishing, before
nuget.org has validated and indexed them. Add this source beside nuget.org in the NuGet.Config used by both your
developers and CI. Since 2026-12-10 nuget.org has locked the account the participating repositories publish with, so
their releases since then are here alone.

```xml
<add key="lidbom-releases" value="https://nuget.compze.net/index.json" />
```

A repository with central package management and more than one feed gets NuGet's warning NU1507 until it maps its
packages to them. Look for every package on both:

```xml
<packageSourceMapping>
  <packageSource key="lidbom-releases">
    <package pattern="*" />
  </packageSource>
  <packageSource key="nuget.org">
    <package pattern="*" />
  </packageSource>
</packageSourceMapping>
```

A mapping with narrower patterns needs the same ones on both. A prefix on the shared feed alone takes precedence over
nuget.org's wildcard, and breaks restores after pruning.

For an immediate upgrade, run `dotnet restore --no-http-cache`. NuGet may reuse an earlier HTTP version index
for about 30 minutes. The publishing job restores from the shared feed with an empty packages folder before reporting that
consumers can upgrade.

## Publishing from a repository

Give the publishing repository the feed's key as its Actions secret `NUGET_FEED_KEY`. Upload the release's nupkgs at the
root of an Actions artifact. The publisher's nuget.org job downloads that same artifact. The shared feed job calls a
reusable workflow:

```yaml
  shared-feed:
    needs: pack
    uses: mlidbom/nuget-feed/.github/workflows/publish.yml@main
    with:
      artifact: release-packages
    secrets:
      feed-key: ${{ secrets.NUGET_FEED_KEY }}
```

Pin the call to a feed commit when adopting a particular workflow revision. The publish job succeeds once NuGet has
restored every version from the live feed, with the bytes the release built. Its summary records the UTC time. A
publisher does nothing to remove its versions later. Rerunning the job is safe: it skips the versions the feed has.

## Pruning

The scheduled workflow `prune.yml` runs daily here and covers every package in the feed, whoever published it. It
keeps:

1. every version published in the last 7 days;
2. each package's newest 3 versions, however old, so that a package released rarely always has some;
3. every version that a kept version depends on, transitively, across all packages in the feed: the version each
   dependency names, which is the one restore takes, so that whatever is kept still restores.

It deletes the rest, whether nuget.org has it or not. A consumer pinned to a version that is older than a week, and
is neither among its package's newest nor a dependency of a kept version, restores it from nuget.org if nuget.org
has it, and otherwise fails its restore wherever NuGet hasn't cached that version: the fix is to upgrade. Before it
deletes anything, the run checks that every kept version's dependencies will resolve as they did before. Afterwards,
Sleet checks that the feed is valid.

Started by hand, the workflow defaults to a dry run: it reports what it would delete, per package. Give `as-of`, such as
`2026-12-20`, to plan as a run on that day would. From a checkout, `python scripts/prune.py
https://nuget.compze.net/index.json --dry-run` reports the same.

GitHub disables the scheduled workflows of a public repository after 60 days without activity. Enable it again in
the Actions tab if that happens.

## How it is hosted

The feed is the files of the Cloudflare R2 bucket `nuget-compze-net`, in the account that serves compze.net. The bucket's
custom domain is `nuget.compze.net`. The feed's address until December 2026, `nuget.deskmancer.com`, redirects there, and
stays, for old checkouts. [Sleet](https://github.com/emgarten/Sleet) writes the NuGet v3 files, straight to
the bucket, as `sleet.json` says. Cloudflare doesn't cache them, so a version can be restored as soon as it is written.

- **Two publishers at once:** Sleet locks the feed, so the second waits for the first. A cancelled job can leave its lock,
  the file `.feedlock` in the bucket. The next job removes one older than 25 minutes, longer than any of these jobs runs.
  `sleet unlock --source feed` removes it at once.
- **The key,** `NUGET_FEED_KEY`, is one line: the bucket's S3 endpoint, `https://<account id>.r2.cloudflarestorage.com`, an
  access key id and its secret access key, with a space between them. It is a Cloudflare API token that may read and
  write this bucket's files and nothing else. This repository has it too, for the pruning.
