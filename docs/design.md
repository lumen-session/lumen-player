# lumen-player: design and plan

Approved on 2026-12-26. A player for music and video over libmpv, see-through as the rest of Lumen, to be used instead
of bare mpv.

## What it is
- The visualizer is the whole window, edge to edge over the glass; the texts and buttons float on it and go away when
  the pointer rests. A video takes the visualizer's place.
- No frame of its own: round corners and the shadow of the window are the compositor's, the edges to resize by the player's.
- Opacity, shadow and outline are Lumen Settings' (`lumen_theme`), for texts, icons and the visualizer.
- Styles: `_SHAPES` in `lumen_player_visual`, each a distance to its shape, so shadow and outline come by themselves; colours
  of the cover or of the theme. Each is a shader program of its own, made the first time it is drawn: the others cost nothing.
- Queue (drag, folders, search, reorder, shuffle, repeat, m3u8), every tag of the file, lyrics (tag or .lrc, synced),
  equalizer, even volume, no gaps, speed, chapters, subtitles, audio tracks, screenshots, mini mode, MPRIS with its
  track list (the shelf's island), and it remembers the queue and where a video was left.
- Not now: a library, editing tags, streaming.

## Ways considered
- mpv in a window of its own, embedded: impossible on Wayland. libmpv's render API into a GtkGLArea: chosen.
- The sound of the visualizer from PipeWire's monitor: hears other programs, and nothing when muted. ffmpeg decodes the
  same file beside it, read at the position mpv says: chosen.

## Parts
| file | does | tested by |
|---|---|---|
| `lumen_player_mpv` | libmpv through ctypes: commands, properties, events, render | mpv_test |
| `lumen_player_sound` | decodes with ffmpeg; levels, wave and peaks at a position | sound_test |
| `lumen_player_visual` | the shader: shape as a distance, so shadow and outline are exact | window test, pixels |
| `lumen_player_tags` | ffprobe: tags, streams, lyrics, cover and its colours | tags_test |
| `lumen_player_queue` | order, shuffle, repeat, m3u8, folders, what is kept | queue_test |
| `lumen_player_mpris` | org.mpris.MediaPlayer2 with TrackList | window test |
| `lumen-player` | the window | window test |

## What must not break it
Names that are not UTF-8 or begin with a dash; files that are not media, or vanish; a playlist that names itself or a
URL; tags of several megabytes or with markup; a folder of thousands of files.
