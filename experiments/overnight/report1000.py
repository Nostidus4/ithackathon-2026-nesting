"""Verify exported metrics and prepare Vietnamese text for the organizers."""
import csv, math, statistics, sys, time
from pathlib import Path

out = Path(__file__).resolve().parents[2]/'results/bench/full1000'
target = out/'BTC_1000.csv'
preview = '--preview' in sys.argv
if preview:
    target = out/'partial.csv'
while not target.exists():
    if time.time()-(out/'run.log').stat().st_mtime > 900:
        raise RuntimeError('KAS stopped updating. Check error.log.')
    time.sleep(30)
with target.open() as fp:
    rows = list(csv.DictReader(fp))
ids = {r['id'] for r in rows}
assert len(ids)==len(rows)
if not preview:
    assert ids=={f'set_{i:06}' for i in range(1000)}
for r in rows:
    assert r['valid']=='True'
    for key,length in [('util_used_pct',float(r['xmax_mm'])),('util_sheet_pct',6000)]:
        value = int(r['n'])*float(r['kit_mm2'])/(15*length)
        assert 0 < value <= 100 and math.isclose(value,float(r[key]))
def mean(key):
    return f'{statistics.mean(float(r[key]) for r in rows):.4f}'.replace('.',',')
text = f"""Dạ, đội em đã hoàn tất thực nghiệm KAS trên {len(rows):,} file khác nhau của BTC. Tất cả nghiệm đều hợp lệ theo trình kiểm tra của KAS.

Đội em dùng cấu hình mặc định, seed 0, 8 luồng và ngân sách 100 giây mỗi file. Đội em kiểm tra lại 550 nghiệm đã lưu và chạy bổ sung {len(rows)-550} file còn lại.

Util trung bình theo chiều dài vải thực tế sử dụng là {mean('util_used_pct')}%. Nếu tính trên toàn bộ tấm vải 6.000 × 1.500 mm thì Util trung bình là {mean('util_sheet_pct')}%. Cả hai chỉ số đều là trung bình cộng của tỷ lệ từng file, mỗi file có trọng số bằng nhau.

Mức 82,8% trong báo cáo ban đầu được đo trên 200 file dev, chọn nghiệm có số bộ cao hơn giữa hai cấu hình cho từng file. Kết quả trên toàn bộ dữ liệu dùng một cấu hình cố định để việc so sánh nhất quán ạ.
""".replace('1,000','1.000')
if preview:
    print('PREVIEW ONLY',len(rows),mean('util_used_pct'),mean('util_sheet_pct'))
else:
    (out/'Tra_loi_BTC.txt').write_text(text)
    print(text)
