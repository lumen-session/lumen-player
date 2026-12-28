# lumen-player

lumen-player: music and videos, with a visualizer over the whole window.

Part of [Lumen](https://github.com/lumen-session/lumen-session). It plays with mpv's library (`libmpv2`), and needs NumPy and
`ffmpeg` for the visualizer and the tags. What it does and its keys are in
[configuration.md](https://github.com/lumen-session/lumen-session/blob/main/docs/configuration.md#the-programs-of-the-session);
why it is as it is, in [docs/design.md](docs/design.md).

## Build

```sh
meson setup build --prefix=$PREFIX && meson install -C build
```

## Test

At run time and in its tests it uses: [lumen-common](https://github.com/lumen-session/lumen-common). From a checkout of
[lumen-session](https://github.com/lumen-session/lumen-session), with this repository in `components/lumen-player`:

```sh
./fetch.sh && ./build.sh $PREFIX lumen-player && ./test.sh $PREFIX lumen-player
```
