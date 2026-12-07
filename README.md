# fumi

fumi は、名前の付いたエージェントの起動の情報（引数・環境変数・cwd・種類・セッション ID など）を記録し、問い合わせに答える道具です。記録はマシンのユーザーごとに 1 つの常駐サーバーが持ち、再起動のあとも残ります。エージェントを後で同じ引数で立て直したいときに使います。

記録は「名前空間」と「名前」の組で区別します。名前空間は使う側が決める文字列です（たとえば環境のパス）。

Python 3.8 以降の標準ライブラリだけで動きます。Linux・macOS・Windows で使えます。

## 導入

```sh
git clone https://github.com/rkitamu/fumi.git ~/src/fumi
~/src/fumi/install.sh        # ~/.local/bin/fumi にリンクする
```

Windows では `python fumi <サブコマンド>` の形で実行します。

## 使い方

サーバーは、最初にクライアントを使ったときに裏で起動します。自分で起動する必要はありません。

```sh
# 起動の情報を記録する（同じ名前の記録は置き換え、セッション ID は空に戻る）
fumi register myns alice --kind claude --cwd ~/repo --env ROLE=lead --meta tab=main -- claude --model opus

# セッション ID を書く
fumi session myns alice 0b6f...

# 1 つ取り出す（JSON 1 つ）
fumi get myns alice

# 一覧（1 行に JSON 1 つ）。名前空間を省くと全部
fumi list myns

# 消す（複数の名前を並べられる。無い名前は無視する）
fumi remove myns alice bob

# サーバーを止める（記録は残る）
fumi stop
```

記録の形:

```json
{"namespace": "myns", "name": "alice", "kind": "claude", "cwd": "/home/me/repo",
 "argv": ["claude", "--model", "opus"], "env": {"ROLE": "lead"}, "meta": {"tab": "main"},
 "session_id": "0b6f...", "updated_at": "2026-12-08T10:00:00+0900"}
```

終了コード: 0 は成功、1 は要求を断られた（記録が無いなど）、2 は使い方の誤り、3 はサーバーにつながらなかった。

状態は `~/.local/state/fumi/` に置きます。環境変数 `FUMI_STATE_DIR` で別の場所にできます。

## テスト

```sh
python3 -m unittest discover -s tests
```
