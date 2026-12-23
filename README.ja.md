# ishimine-plugins

[English](README.md) | 日本語

Claude Code / Cowork 用のプラグインマーケットプレイスです。

## プラグイン

### [print3d-modeler](plugins/print3d-modeler/README.ja.md)

対話しながら、3D プリンタで印刷できるモデルを設計します。Blender などのモデリングソフトは不要です。作りたいものを伝えると、Claude が大きさや形を質問しながら Claude 3D Builds でモデルを作り（画面で回したり寸法を動かしたり、直したい場所にコメントしたりできます）、独立した 3 体のレビュアーが印刷できるか・要望を満たしているか・スライサーの印刷設定が合っているかをチェックします。納得できたら、プリンタのベッドに並べた 3MF / STL を、必要な印刷設定と一緒に出力します。Bambu Lab A1 mini などのプリンタでそのまま印刷できます。

進み方・3D Builds での確認とコメント・設定は [プラグインの README](plugins/print3d-modeler/README.ja.md) をご覧ください。

## インストール

Claude デスクトップアプリでは、左側のサイドバーで「カスタマイズ」を開いて「プラグイン」タブに移動し（Cowork では先に「Cowork」タブを開きます）、「追加」→「マーケットプレイスを追加」→「リポジトリから追加」を選んで `TomokiIshimine/ishimine-plugins` を入力します。あとは一覧から print3d-modeler を選んで「追加」します。手順と公式ヘルプは [プラグインの README](plugins/print3d-modeler/README.ja.md#インストール) にあります。

Claude Code では、マーケットプレイスを追加してから、プラグインを入れます。

```
/plugin marketplace add TomokiIshimine/ishimine-plugins
/plugin install print3d-modeler@ishimine-plugins
```

## ライセンス

MIT（[LICENSE](LICENSE)）。
