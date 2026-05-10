-- 株式の当初投資額（円）。債券は既存の bond_face_value を投資額表示に使用。

alter table public.assets
  add column if not exists stock_investment_yen numeric(18, 2);
