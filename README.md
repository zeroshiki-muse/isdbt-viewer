# isdbt-viewer — 1seg リアルタイム視聴アプリ (Rust)

RTL-SDR + gr-isdbt-jp (rx1seg) で受信した 1seg 放送をリアルタイムで表示するアプリ。
受信部と再生部は分離されており、再生部は MPEG-TS を入力として受け取るだけ
なので、1seg でも (将来の) フルセグでも同じものが使える。

## 動作環境

- Ubuntu 26.04 (検証環境): RTL-SDR ドングル、FFmpeg 8.0.1、gr-isdbt-jp 1.1 以降が必要
- 受信には gr-isdbt-jp の C++ スタンドアロン `rx1seg` を使う (Python は不要)。
  `rx1seg` は次の順に探す:
  1. 環境変数 `ISDBT_RX1SEG` (存在するパスのみ有効)
  2. `PATH` 中の `rx1seg` (gr-isdbt-jp の .deb は `/usr/bin/rx1seg` に入れる)
  3. 実行ファイルからの相対パス: リポジトリの隣に置いた
     `<repo>/../gr-isdbt-jp/build/apps/rx1seg`、またはリポジトリ内の
     `<repo>/gr-isdbt-jp/build/apps/rx1seg` (実行ファイルは
     `<repo>/target/{release,debug}/isdbt-viewer` にあるものとする)
  4. カレントディレクトリからの相対パス: `gr-isdbt-jp/build/apps/rx1seg`、
     `../gr-isdbt-jp/build/apps/rx1seg`
  想定する配置は、gr-isdbt-jp の .deb をインストールする形。ビルドツリーから
  使う場合は、2つのリポジトリを並べて置く形:
  ```
  <parent>/
    isdbt-viewer/   (このリポジトリ)
    gr-isdbt-jp/    (ビルド済み。build/apps/rx1seg があること)
  ```
  どれも見つからない場合はエラーを出して終了する。旧 Python フローグラフ用の
  `ISDBT_GRISDBT_BUILD` は不要になった。
- Rust 1.100.1 (`~/.cargo/bin/cargo`)

## ビルド

```sh
cd ~/isdbt-viewer
cargo build --release
```

## インストール

```sh
cd ~/isdbt-viewer
make install   # ~/.local/bin に入る (sudo 不要)
```

`make install` は次を入れる:

- バイナリ: `~/.local/bin/isdbt-viewer`
- ランチャー: `~/.local/share/applications/isdbt-viewer.desktop`
- アイコン: `~/.local/share/icons/hicolor/scalable/apps/isdbt-viewer.svg`
- 設定: `~/.local/bin/channels.toml` (初回のみ。2回目以降は上書きしないため、画面で保存した音声モード等の設定が消えない。リポジトリ側の channels.toml を更新した場合は手でコピーすること)

なお、インストール先の channels.toml は tv-viewer と共有される (同じパス)。tv-viewer の channels.toml は [[web]] を追加した上位互換で、isdbt-viewer は [[web]] を無視して読めるため、どちらが入っていても isdbt-viewer は動く。

インストール後はアプリメニューから「isdbt-viewer」(1seg ビューア) を選んで起動できる。`~/.local/bin` が PATH に入っていない場合は、再ログインするか `~/.profile` を確認すること。

システム全体に入れる場合 (sudo が必要):

```sh
sudo make install PREFIX=/usr/local
```

アンインストール:

```sh
make uninstall   # PREFIX/DESTDIR を指定した場合は同じものを付けること
```

アンインストールしても `channels.toml`（GUIで保存した音声モード等の設定）は残ります。不要な場合は手動で削除してください。

パッケージング用にステージングする場合: `make install DESTDIR=/tmp/stage`

## 起動方法

```sh
# ライブ視聴 (ch27 NHK G で自動起動)
./target/release/isdbt-viewer

# 録画TSファイルの再生
./target/release/isdbt-viewer --file <録画TSファイル>

# ヘッドレス復号テスト (GUIなしで復号し、1枚PNGを保存)
./target/release/isdbt-viewer --play-file <ts> --png-out /tmp/frame.png

# ヘッドレス受信テスト (GUIなしで約20秒受信し、パケット数・sync率を表示)
./target/release/isdbt-viewer --live-test ch27 20

# ヘッドレス受信+復号テスト (最初のフレームが出てから20秒ぶん復号し、PNGを保存)
./target/release/isdbt-viewer --live-decode ch27 20
```

デスクトップで使う場合: `make install` 後はアプリメニューから「isdbt-viewer」を選んで起動できる。ターミナルから上記のコマンドで起動することもできる。
初回起動・チャンネル切替から映像が出るまで 10〜25 秒ほどかかる
(rx1seg 起動 + TMCC ロック + ストリーム判定のため)。
音声は ALSA の既定出力 (48kHz ステレオ) から出る。

## VA-API ハードウェア復号 (オプション、既定はソフトウェア復号)

Haswell iGPU の VA-API で H.264 復号できる (ドライバ Intel i965 2.4.1、
`VAProfileH264ConstrainedBaseline/Main/High` の VLD に対応)。
有効化は2通り (CLI が優先):

```sh
./target/release/isdbt-viewer --hwaccel vaapi            # GUI / --play-file / --live-decode すべてで有効
# または channels.toml に hwaccel = "vaapi" と書く (永続化)
```

要件: `/dev/dri/renderD128` が読めること (render ノードへのアクセス権が必要)。
デバイスは環境変数 `ISDBT_VAAPI_DEVICE` で変更できる。
dpkg 上 `i965-va-driver` は not-installed と表示される環境でも、
`/usr/lib/x86_64-linux-gnu/dri/i965_drv_video.so` が存在すれば動く。

フォールバック: VA-API の初期化・オープンに失敗したら警告を出して
ソフトウェア復号に切り替わる (クラッシュ・終了しない)。
画面の状態行には実際に使われているデコーダが「VA-API」/「ソフトウェア」
と表示される (フレームから判定したもの)。

注意: 1seg (320x180) では CPU 使用率の差はほとんどない。フルセグ
(1920x1080) や弱い CPU で効いてくる想定。Xvfb 上の GUI でも VA-API は
使える (render ノードを直接使うため)。

## チャンネル

`channels.toml` に 9ch (ch18 tvk / ch20 TOKYO MX / ch21 フジ / ch22 TBS /
ch23 テレ東 / ch24 テレ朝 / ch25 日テレ / ch26 NHK E / ch27 NHK G)。
ドングルの周波数誤差 -75ppm の補正 (`指定周波数 = 中心周波数 × (1 - 75e-6)`) と
GI 1/8 を受信側で適用する。

## 音声モード

二重音声 (主音声/副音声) の番組では、1つのステレオ AAC ストリームの
2チャンネルが主音声 (ch 0) / 副音声 (ch 1) になっている (デュアルモノ)。
そのまま再生すると両方の音が同時に聞こえるため、画面上部の
「音声: 主音声 / 副音声 / ステレオ」で切り替える。主音声は ch 0 を両耳へ、
副音声は ch 1 を両耳へ、ステレオはそのまま再生する。切り替えは再起動なしで
次の音声チャンクから反映される。選択は `channels.toml` の `audio_mode`
("stereo" 既定 / "main" / "sub") に保存され、次回起動時にも使われる。

## 構成

- `src/receiver.rs` — `Receiver` トレイト。`Rx1segReceiver` は
  gr-isdbt-jp の C++ スタンドアロン `rx1seg` を子プロセスで起動し、
  TS を FIFO 経由で渡す。TMCC ロックは子プロセスの stdout の
  `RX1SEG LOCKED` / `RX1SEG UNLOCKED` 行で検出する。
  `FileReceiver` はファイル再生用。
- `src/player.rs` — ffmpeg-next で TS を分離・復号。映像 H.264 → RGB24、
  音声 AAC → f32 ステレオ 48kHz。arib クレートで SDT からサービス名を取得し、
  TS バイトを tee して arib パーサにも流す。
- `src/app.rs` — eframe UI: チャンネル一覧、映像、番組情報、ロック状態、再生/停止、音声モード。
- `src/audio.rs` — cpal 音声出力 (失敗時は映像のみで続行)。音声モード
  (主音声/副音声/ステレオ) のチャンネル振り分けもここで行う。
- `scripts/rx1seg_live.py` — 旧ライブ用フローグラフ (Python)。現在は既定の
  受信経路としては使われず、リポジトリに残してあるだけ。現行の受信は
  `rx1seg` (gr-isdbt-jp) による。

## A/V 同期

音声をマスタークロックとする PTS スケジューリングで映像と音声を合わせる。

- 音声マスタークロック: cpal のコールバックが実際に消費したサンプル数から
  音声クロックを作る (cpal 0.18.2 に公開のストリーム時刻 API はない)。
  無音 (アンダーラン) はクロックを進めない。
- 映像は PTS でスケジューリング: 音声クロックがフレームの PTS に達したら
  表示する。150ms 以上遅れたフレームは破棄し、早いフレームは待つ。
- 開始時: クロックの原点は最初の音声 PTS のまま。最初の映像フレーム到着時に
  キュー内の映像より前の音声を破棄してカウントし、クロックを早送りする。
  開始・切替時はクロックをリセットする。
- 音声クロックが止まった場合のフォールバック: 1 秒以上クロックが進まない
  ことを検出して壁時計ペースに切り替える。音声クロックが再開すれば
  そちらに戻る。これがないと、音声が出ない環境で映像が完全に止まってしまう。
- 固定オフセットの微調整: `--audio-delay-ms N` (または `channels.toml` の
  `audio_delay_ms`) で調整できる。既定は 0。正の値で映像を遅らせる。
- ファイル再生も PTS スケジューリングで実時間ペースになる。

## 既知の制限

- EPG の番組タイトルはまだ表示されない (サービス名は表示される)。
  EIT の running event が取れていない。
- チャンネル切替・起動直後は映像まで 10〜25 秒かかる。
- ffmpeg のストリーム判定はライブ入力では probesize/analyzeduration を
  小さくしている (既定の 5MB だと 1seg の速度では約 96 秒かかるため)。
- プローブがフレームレートも取り逃すと、状態行が `320x180 0.0fps` と
  表示されることがある (映像自体は 15fps で出る。表示のみの問題)。
  fps は開いた時点の `avg_frame_rate` を使っているため。直すなら
  復号フレームのタイムスタンプから実測する。
- Xvfb など描画が遅い環境では描画速度が律速になることがある
  (フレームは破棄されず、表示が遅れるだけ)。

## gr-isdbt 統合 (2026-12-15 に C++ スタンドアロンへ切り替え済み)

受信は gr-isdbt-jp (日本のテレビ向け派生版) の C++ スタンドアロン
`rx1seg` を子プロセスで起動する形になった (Python フローグラフからの
切り替え)。`rx1seg` は gr-isdbt-jp 1.1 の .deb で `/usr/bin/rx1seg`
に入る。残る選択肢:

- Rust が rtlsdr-nusb 等でドングルを直接開き、IQ をフローグラフの
  file source にパイプする (受信制御を Rust 側に寄せる)。
- 長期的には ISDB-T 復調そのものを Rust で実装する (現状、使える
  Rust クレートは存在しない)。

## ライセンス

- Rust ソース (`src/*.rs`)、テスト用スクリプト
  (`scripts/strip_sps_pps.py`)、設定ファイル (`channels.toml`)、
  この README は Muse (零式、Meta の AI エージェント) が生成し、
  **CC0 1.0 Universal** の下でパブリックドメインに帰属させたもの。
  全文は `CC0-1.0.txt` を参照。「零式」は、ユーザーがこの Muse エージェントに
  付けた名前である。
- `scripts/rx1seg_live.py` は gr-isdbt の
  `examples/rx_1seg_demo.grc` をもとにしたもので、
  **GNU General Public License v3 以降 (GPL-3.0-or-later)**
  の下で配布する。全文は `GPL-3.0.txt` を参照。
  実行時の受信には gr-isdbt-jp の `rx1seg` (同じく GPL-3.0-or-later、
  別プロセスとして起動) を使う。詳細は `NOTICE.md` を参照。
- 依存クレート (`Cargo.toml` 参照) は各クレート独自のライセンスに従う。

詳細は `NOTICE.md` を参照。配布時の注意点 (GPL が付くのは
`scripts/rx1seg_live.py` のみで、Rust コードは CC0 のままである
理由など) もそちらに書いてある。

開発の経緯は `CHANGELOG.md` を参照。
