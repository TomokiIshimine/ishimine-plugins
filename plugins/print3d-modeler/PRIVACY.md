# Privacy policy

English | [日本語](#プライバシーポリシー)

Applies to: the print3d-modeler plugin for Claude Code and Cowork, published by Tomoki Ishimine.
Last updated: 2026-11-07.

## Summary

print3d-modeler has no server, account, API key or telemetry. The author does not collect, receive, store or share any data about you, your conversations or your models.

## What the plugin does where it runs

The plugin runs in the environment where Claude runs commands: in Cowork, an environment in Claude's cloud; in Claude Code on your own computer, that computer.

- **Downloads.** On first run, and again only when `runtime/requirements.txt` changes, `runtime/setup_env.sh` runs `pip` to download trimesh, manifold3d and their dependencies from PyPI (pypi.org and files.pythonhosted.org). The plugin fetches nothing else from the network. PyPI's own privacy policy applies to those downloads.
- **Programs it runs.** `setup_env.sh` (creates a Python virtual environment and installs the packages) and the plugin's own Python modules, which read the print file that Claude 3D Builds writes. They run in that environment and send nothing anywhere.
- **Files it writes.** Your models go in `print3d/` under the folder you choose. The Python environment goes in the same environment, in the plugin's data folder that Claude Code provides, or `~/.print3d-modeler/` when there is none. Nothing is written anywhere else.
- **No viewer of its own.** The model is shown in Claude 3D Builds; the plugin ships no web page or viewer.

## Data handled by Claude, not by this plugin

Your conversation with Claude, and the Claude 3D Builds design Claude makes for your model (an artifact with the model's shape, part names, comments and your comments on it), are handled by Anthropic under Anthropic's privacy policy, as with any other use of Claude. The plugin does not change that.

## Removing data

Delete the `print3d/` folder to remove your models, and the plugin's data folder (or `~/.print3d-modeler/`) to remove the Python environment. Uninstalling the plugin from Claude Code normally removes its data folder too.

## Changes and contact

Changes to this policy are made in this file and recorded in the repository's history. For questions, open an issue in the GitHub repository TomokiIshimine/ishimine-plugins.

---

# プライバシーポリシー

対象：Tomoki Ishimine が公開している Claude Code / Cowork 用プラグイン print3d-modeler。
最終更新：2026-11-07。

## 概要

print3d-modeler にはサーバー・アカウント・API キー・テレメトリはありません。作者があなたや会話、モデルについてのデータを集めたり、受け取ったり、保存したり、第三者に渡したりすることはありません。

## プラグインが動く場所ですること

プラグインは、Claude がコマンドを実行する環境で動きます。Cowork では Claude のクラウド上の環境、自分のコンピューターで動かす Claude Code ではそのコンピューターです。

- **ダウンロード**：初回と、`runtime/requirements.txt` が変わったときだけ、`runtime/setup_env.sh` が `pip` で trimesh・manifold3d とその依存パッケージを PyPI（pypi.org と files.pythonhosted.org）から取得します。それ以外にネットワークから取得するものはありません。この取得には PyPI のプライバシーポリシーが適用されます。
- **実行するプログラム**：`setup_env.sh`（Python の仮想環境を作ってパッケージを入れる）と、Claude 3D Builds が書き出す印刷ファイルを読むプラグイン自身の Python モジュール。どれもその環境の中で動き、どこにも送信しません。
- **書き込むファイル**：モデルは選んだフォルダの下の `print3d/` に保存します。Python 環境は同じ環境の中の、Claude Code が用意するプラグイン用のデータフォルダ、無ければ `~/.print3d-modeler/` に作ります。それ以外の場所には書き込みません。
- **独自のビューアはありません**：モデルは Claude 3D Builds で表示します。プラグインにはウェブページやビューアは入っていません。

## プラグインではなく Claude が扱うデータ

Claude との会話や、Claude がモデルのために作る Claude 3D Builds の設計（モデルの形・部品名・コメントと、あなたが付けたコメントを含むアーティファクト）は、Claude の他の使い方と同じく、Anthropic のプライバシーポリシーのもとで Anthropic が扱います。このプラグインがそれを変えることはありません。

## データの削除

モデルは `print3d/` フォルダを、Python 環境はプラグイン用のデータフォルダ（または `~/.print3d-modeler/`）を削除すれば消えます。Claude Code からプラグインをアンインストールすると、通常はプラグイン用のデータフォルダも削除されます。

## 変更と問い合わせ

このポリシーの変更はこのファイルで行い、リポジトリの履歴に残ります。質問は GitHub リポジトリ TomokiIshimine/ishimine-plugins の Issue でお寄せください。
