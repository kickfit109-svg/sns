/* ===================================================================
   パーソナルジム109 LP 設定ファイル
   ここだけ書き換えれば、全ページのLINEボタンと計測タグに反映されます。
   空欄（""）の項目は読み込まれません。
   =================================================================== */
window.PG109_CONFIG = {
  /* LINE公式アカウントの友だち追加URL（全ボタン共通） */
  instagramUrl: "https://www.instagram.com/takao_workout109/",
  lineUrl: "https://lin.ee/vKigcTZ",

  /* 流入元ごとに友だち追加URLを分ける場合（Lステップ等の流入経路分析用）
     例: instagram: "https://lin.ee/xxxxxxx"
     キーは URL の utm_source の値。一致しなければ lineUrl を使います。 */
  lineUrlBySource: {
    // instagram: "",
    // google: "",
    // meta: ""
  },

  /* Googleタグマネージャー（例: "GTM-XXXXXXX"）
     GTMを使う場合は、GA4・広告タグはGTM側で設定し、下の ga4Id などは空欄にしてください。 */
  gtmId: "",

  /* Google Analytics 4 の測定ID（例: "G-XXXXXXXXXX"） */
  ga4Id: "",

  /* Google広告のコンバージョン（例: adsId "AW-123456789", adsLineLabel "AbCdEfGhIjk"） */
  adsId: "",
  adsLineLabel: "",

  /* Metaピクセル ID（例: "1234567890123456"） */
  metaPixelId: "",

  /* お客様の声：実在するGoogle口コミだけを、ご本人の了承を得て入れてください。
     空のままならLPには表示されません。
     例: { text: "口コミ本文", name: "40代女性（Googleマップの口コミより）" } */
  reviews: [],

  /* トレーナーの保有資格：確認できたものだけを入れてください。空なら表示されません。
     例: "NSCA-CPT", "健康運動指導士" */
  qualifications: []
};
