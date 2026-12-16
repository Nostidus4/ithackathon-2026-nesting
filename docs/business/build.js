const d = require('../proposal/node_modules/docx');
const fs = require('fs');
const {Document,Packer,Paragraph,TextRun,Table,TableRow,TableCell,WidthType,AlignmentType,ShadingType,BorderStyle,HeadingLevel,Footer,PageNumber}=d;
const F='Arial', ACC='1F4E79';
const run=(t,o={})=>new TextRun({text:t,font:F,size:o.size||20,bold:o.b,italics:o.i,color:o.color});
const P=(t,o={})=>new Paragraph({spacing:{after:o.after??100,line:276},alignment:o.al,children:Array.isArray(t)?t:[run(t,o)],bullet:o.bullet?{level:0}:undefined});
const B=t=>P(t,{bullet:true,after:50});
const H=(t,l=1)=>new Paragraph({heading:l==1?HeadingLevel.HEADING_1:HeadingLevel.HEADING_2,spacing:{before:l==1?220:140,after:100},keepNext:true,children:[run(t,{size:l==1?26:22,b:true,color:ACC})]});
const bd={style:BorderStyle.SINGLE,size:4,color:'BFBFBF'};
const borders={top:bd,bottom:bd,left:bd,right:bd};
function T(rows,widths,o={}){
  const tot=widths.reduce((a,b)=>a+b,0);
  return new Table({width:{size:tot,type:WidthType.DXA},columnWidths:widths,rows:rows.map((r,i)=>new TableRow({tableHeader:i==0,cantSplit:true,children:r.map((c,j)=>new TableCell({borders,width:{size:widths[j],type:WidthType.DXA},margins:{top:40,bottom:40,left:80,right:80},
    shading:i==0?{type:ShadingType.CLEAR,fill:ACC,color:'auto'}:(o.hl&&o.hl.includes(i)?{type:ShadingType.CLEAR,fill:'E8F0F8',color:'auto'}:undefined),
    children:[new Paragraph({alignment:j==0?AlignmentType.LEFT:AlignmentType.CENTER,children:[run(String(c),{size:o.size||17,b:i==0,color:i==0?'FFFFFF':undefined})]})]}))}))});
}
const gap=()=>P('',{after:60});
const note=t=>P(t,{i:true,size:17,after:80});
const kids=[];
kids.push(new Paragraph({spacing:{after:60},children:[run('Báo cáo chi phí vận hành và hiệu quả kinh tế của KAS-AI',{size:34,b:true,color:ACC})]}));
kids.push(P('Dành cho xưởng may cân nhắc triển khai giải pháp tối ưu sơ đồ cắt (marker nesting) và dự báo lượng vải. IT Hackathon 2026. Ngày lập: 16/12/2026.',{i:true,size:18}));

kids.push(H('Tóm tắt điều hành'));
kids.push(P([run('Kết luận: ',{b:true}),run('KAS-AI chạy hoàn toàn trên CPU của một máy tính thông thường, không cần GPU, không cần mạng, không có phí bản quyền. Chi phí vận hành ước tính cỡ 2,5 triệu đồng/tháng (kể cả khấu hao phần cứng, điện, thời gian nhân sự và chi phí triển khai ban đầu quy đổi), trong khi mức tiết kiệm vải đo được (2,9% đến 7,7% vải trên mỗi kit) tương ứng 43,5 triệu đồng/tháng ở kịch bản thận trọng nhất và 220 triệu đồng/tháng ở kịch bản cơ sở. Thời gian hoàn vốn tính theo ngày đến vài tuần nếu mức tiết kiệm đo được trên bộ dữ liệu thử nghiệm giữ nguyên ở xưởng thật. Đây là điều kiện cần kiểm chứng bằng pilot 2 đến 4 tuần (mục 6).')]));
kids.push(T([
 ['Chỉ số','Giá trị','Nguồn / tính chất'],
 ['Tốc độ (100 s/marker, 8 luồng)','36 marker/giờ, 864/ngày/máy','Đo thực tế (wall ≤ 97,1 s)'],
 ['Tài nguyên','1 file chạy ~1,5 MB, RAM đỉnh ~108 MB, CPU','Đo thực tế'],
 ['Tiết kiệm vải/kit','2,9% đến 7,7% (cơ sở 5,5%)','Đo trên mini_30, 1 seed'],
 ['Chi phí vận hành','~2,5 triệu đ/tháng (~26 đ/marker tính riêng máy + điện)','Giả định minh họa, mục 2'],
 ['Tiết kiệm/tháng, thận trọng','43,5 triệu đ (50.000 m, 30.000 đ/m, 2,9%)','Công thức, đầu vào giả định'],
 ['Tiết kiệm/tháng, cơ sở','220 triệu đ (100.000 m, 40.000 đ/m, 5,5%)','Công thức, đầu vào giả định'],
 ['Hoàn vốn (đầu tư ban đầu 55 triệu đ)','~8 ngày (cơ sở); ~39 ngày (thận trọng); ~38 ngày nếu chỉ hiện thực hóa 20% mức cơ sở','Tính từ mô hình mục 3'],
 ['Sai số dự báo vải/kit','1,89% (chỉ đặc trưng); 1,37% sau 2 s chạy kas','Đo trên eval-200'],
],[3000,3700,2900],{hl:[7]}));
kids.push(note('Lưu ý: đơn giá vải, sản lượng vải hàng tháng, giá máy và nhân công là giả định minh họa, không phải thống kê ngành; xưởng thay số của mình vào công thức ở mục 3. Mức tiết kiệm đo so với các cài đặt truyền thống do nhóm tự viết, chưa so với phần mềm CAD thương mại.'));

kids.push(H('1. Khối lượng công việc và thông lượng'));
kids.push(P('KAS chạy tuần tự một marker tại một thời điểm với 8 luồng trên máy 8 nhân (Apple M1 Pro). Thời gian thực của mỗi marker không vượt ngân sách cài đặt đáng kể (tối đa 97,1 s khi đặt 100 s). Nếu chạy song song nhiều marker trên cùng máy, chúng chia sẻ cùng các nhân CPU nên tổng thông lượng không tăng tuyến tính; để tăng thông lượng cần thêm máy.'));
kids.push(T([
 ['Ngân sách/marker','Marker/giờ','Marker/ngày (8 giờ)','Marker/ngày (24 giờ)','n/UB (mini_30)','Mất so với 100 s'],
 ['10 s','360','2.880','8.640','0,8361','-1,5% số kit/tấm'],
 ['30 s','120','960','2.880','0,8434','-0,7%'],
 ['60 s','60','480','1.440','0,8490','0'],
 ['100 s','36','288','864','0,8490','0 (tham chiếu)'],
],[1500,1300,1700,1700,1500,1900]));
kids.push(note('Nguồn: log dev-200/eval-200 và results/bench/compare. n/UB là số kit trên mỗi tấm 6000x1500 chia cho cận trên diện tích. Trên eval-200 ở 100 s: 0,8422. "Mất" = (0,8490 - n/UB)/0,8490, tính từ số đo.'));
kids.push(P('Nhận xét: đường cong chất lượng gần như phẳng sau 60 s. Một xưởng cần phản hồi tức thời (báo giá, thử nhiều phương án) có thể dùng 10 s với chi phí khoảng 1,5% kit/tấm so với mức tốt nhất đo được; marker cuối cùng chốt lệnh cắt nên chạy 60 đến 100 s. Với quy mô tham chiếu 100.000 m vải/tháng, một máy chạy 100 s đã đủ cho 6.000 đến 25.000 marker/tháng, nhiều hơn nhu cầu thông thường của một xưởng vừa (số marker thực tế của xưởng chưa được khảo sát; cần dữ liệu thật).'));

kids.push(H('2. Mô hình chi phí vận hành'));
kids.push(T([
 ['Hạng mục','Giá trị dùng','Cơ sở'],
 ['Phần cứng','25 triệu đ, khấu hao 48 tháng = 520.833 đ/tháng','GIẢ ĐỊNH: PC/laptop 8 nhân tầm trung; xưởng thay bằng báo giá thực'],
 ['Công suất điện khi tải đầy','30 đến 65 W','GIẢ ĐỊNH: CPU laptop/mini-PC 8 nhân; chưa tra thông số hãng'],
 ['Giá điện','1.987 đ/kWh (sản xuất, <6 kV, giờ bình thường); 3.152 đ/kWh (kinh doanh, <6 kV, giờ bình thường); chưa VAT','Quyết định 1279/QĐ-BCT, hiệu lực 10/5/2025 [S1][S2]. Biểu giá có thể đã đổi sau ngày này'],
 ['Điện/tháng (chạy 24/7 đầy tải)','21,6 đến 46,8 kWh = 42.919 đến 147.514 đ','Tính: W x 24 x 30 / 1000 x giá. Dùng cận trên 147.514 đ'],
 ['Phần mềm','0 đ phí bản quyền','sparrow (MIT), jagua-rs (MPL-2.0): giấy phép mở'],
 ['Nhân sự vận hành','10 giờ/tháng x 60.000 đ/giờ = 600.000 đ','GIẢ ĐỊNH: nạp dữ liệu, kiểm tra kết quả; chưa trừ thời gian tiết kiệm của planner'],
 ['Triển khai ban đầu','30 triệu đ, quy đổi 24 tháng = 1.250.000 đ/tháng','GIẢ ĐỊNH: tích hợp, đào tạo, pilot'],
 ['Tổng vận hành/tháng','~2.518.000 đ','= 520.833 + 147.514 + 600.000 + 1.250.000'],
 ['Đầu tư ban đầu (tiền mặt)','55 triệu đ','= 25 triệu phần cứng + 30 triệu triển khai'],
],[2300,3700,3600],{hl:[8]}));
kids.push(P('',{after:40}));
kids.push(P([run('Chi phí tính trên marker. ',{b:true}),run('Chỉ tính máy và điện, chạy 24/7 đầy tải: (520.833 + 147.514) / (30 x 24 x 36) = ~26 đ/marker ở 100 s, ~2,6 đ/marker ở 10 s. Khi xưởng chạy ít marker hơn công suất, chi phí cố định trên mỗi marker cao hơn nhưng vẫn rất nhỏ so với giá trị vải. Giá trị này phụ thuộc hoàn toàn vào các giả định phần cứng và điện ở bảng trên.')]));
kids.push(P([run('Phương án đám mây (tùy chọn). ',{b:true}),run('Giá niêm yết Microsoft Azure, máy ảo Standard_F8s_v2 (8 vCPU) Linux, vùng Southeast Asia, trả theo giờ: 0,392 USD/giờ (Azure Retail Prices API, truy vấn ngày 16/12/2026) [S3]. Chạy 24/7: 0,392 x 720 = 282 USD/tháng, tương đương ~7,3 triệu đ (GIẢ ĐỊNH tỉ giá 26.000 đ/USD). Chỉ bật khi cần, 176 giờ/tháng (8 giờ x 22 ngày): ~69 USD, ~1,8 triệu đ. Hiệu năng của máy ảo này chưa được đo với KAS (khác CPU, số luồng, tần số so với M1 Pro), nên thông lượng ở mục 1 không áp dụng trực tiếp. Phương án cục bộ giữ dữ liệu rập trong xưởng và rẻ hơn khi dùng thường xuyên.')]));

kids.push(H('3. Mô hình tiết kiệm'));
kids.push(P([run('Công thức: ',{b:true}),run('Tiết kiệm/tháng = V x s x P, trong đó V (m vải/tháng) và P (đ/m) là giả định minh họa của xưởng; s là tỉ lệ vải tiết kiệm lấy từ đo đạc. Ngầm giả định: s trên mỗi kit áp dụng cho toàn bộ lượng vải đi qua marker, và phần tiết kiệm đó chuyển hết thành vải mua ít đi. Giả định này lạc quan, nên có kịch bản stress ở dưới.')]));
kids.push(T([
 ['Giá trị s','Tình huống đo (mini_30)'],
 ['2,9%','Có ràng buộc grain 0/180, so với sparrow cùng 100 s'],
 ['4,7%','KAS 10 s so với cài đặt truyền thống (đến 120 s), cận dưới'],
 ['5,5%','KAS 100 s so với sparrow cùng 100 s (cận bảo thủ 5,5% đến 7,7%)'],
 ['6,3% đến 7,7%','KAS 100 s so với cài đặt truyền thống; 7,7% cũng là cận trên so với sparrow'],
],[1800,7800]));
kids.push(note('Truyền thống = các cài đặt do nhóm tự viết, không phải CAD thương mại. 30 bộ rập huấn luyện, một seed.'));
kids.push(P([run('Bảng tiết kiệm (triệu đ/tháng) với P = 40.000 đ/m; các bảng 30.000 và 60.000 đ/m tuyến tính theo P (nhân 0,75 và 1,5):',{b:true})],{after:60}));
kids.push(T([
 ['s \\ V (m/tháng)','50.000','100.000','500.000'],
 ['2,9%','58,0','116,0','580,0'],
 ['4,7%','94,0','188,0','940,0'],
 ['5,5%','110,0','220,0','1.100,0'],
 ['6,3%','126,0','252,0','1.260,0'],
 ['7,7%','154,0','308,0','1.540,0'],
],[2400,2400,2400,2400],{hl:[3]}));
kids.push(P('',{after:40}));
kids.push(P([run('Ô thấp nhất của cả ba giá (V = 50.000 m, P = 30.000 đ/m, s = 2,9%) cho 43,5 triệu đ/tháng; ô cao nhất (500.000 m, 60.000 đ/m, 7,7%) cho 2.310 triệu đ/tháng.',{})]));
kids.push(H('Hoàn vốn, ROI và điểm hòa vốn',2));
kids.push(P('ROI tháng = (Tiết kiệm - Chi phí vận hành) / Chi phí vận hành, với chi phí vận hành 2,518 triệu đ/tháng. Hoàn vốn (ngày) = Đầu tư ban đầu 55 triệu đ / ((Tiết kiệm - điện - nhân sự) / 30). Điểm hòa vốn V* = Chi phí vận hành / (s x P).'));
kids.push(T([
 ['Kịch bản','Tiết kiệm/tháng','ROI/tháng','Hoàn vốn'],
 ['Thận trọng: 50.000 m, 30.000 đ/m, s 2,9%','43,5 triệu','16x (1.627%)','~39 ngày'],
 ['Trung bình: 100.000 m, 30.000 đ/m, s 2,9%','87,0 triệu','34x','~19 ngày'],
 ['Cơ sở: 50.000 m, 40.000 đ/m, s 5,5%','110 triệu','43x','~15 ngày'],
 ['Cơ sở: 100.000 m, 40.000 đ/m, s 5,5%','220 triệu','86x','~8 ngày'],
 ['Lớn: 500.000 m, 40.000 đ/m, s 5,5%','1.100 triệu','436x','~1,5 ngày'],
 ['Stress: 100.000 m, 40.000 đ/m, s 5,5% chỉ hiện thực hóa 20%','44 triệu','16x','~38 ngày'],
 ['Stress nặng: kịch bản thận trọng chỉ hiện thực hóa 20%','8,7 triệu','2,5x (245%)','~7 tháng'],
],[4600,1700,1500,1800],{hl:[4]}));
kids.push(note('ROI rất lớn vì chi phí vận hành nhỏ so với giá trị vải; con số này chỉ đáng tin nếu mức tiết kiệm s thật sự đạt được ở xưởng. ROI ở các dòng 1 đến 6 là bội số của chi phí vận hành hằng tháng (ví dụ 16x nghĩa là tiết kiệm ròng gấp 16 lần chi phí vận hành).'));
kids.push(P('Điểm hòa vốn V* (m vải/tháng, chi phí vận hành 2,518 triệu đ):',{after:60}));
kids.push(T([
 ['s \\ P','30.000 đ/m','40.000 đ/m','60.000 đ/m'],
 ['2,9%','~2.895','~2.171','~1.447'],
 ['5,5%','~1.526','~1.145','~763'],
 ['7,7%','~1.090','~818','~545'],
],[2400,2400,2400,2400]));
kids.push(note('Tức là chỉ cần xưởng cắt từ khoảng 550 đến 2.900 m vải/tháng là tiết kiệm đã bù chi phí vận hành, ở các giả định trên.'));

kids.push(H('4. Giá trị của dự báo lượng vải'));
kids.push(P('Bộ dự báo (Ridge trên 21 đặc trưng của bộ rập) trả về lượng vải/kit trong khoảng 1 ms/đơn hàng (trích đặc trưng ~0,8 ms), thay vì chờ 100 s cho mỗi mã hàng. Giá trị nghiệp vụ: báo giá và ước mua vải gần như tức thời, và phản hồi cho designer rập (rập lồi hơn, ít đỉnh hơn đi cùng tỉ lệ sử dụng vải cao hơn; đây là tương quan, chưa phải nhân quả). Chưa có số đo tiền cho giá trị này nên không đưa vào ROI ở mục 3.'));
kids.push(T([
 ['Phương pháp (eval-200, giữ riêng)','Sai số vải/kit','Đúng chính xác số kit/tấm'],
 ['Baseline hằng số 0,84 x UB','2,39%','61,5%'],
 ['Ridge chỉ đặc trưng rập (~1 ms)','1,89% [1,44; 2,39]','71,0%'],
 ['Hai giai đoạn: Ridge + 2 s đầu của kas','1,37% [0,98; 1,81]','78,0%'],
],[4600,2500,2500]));
kids.push(P('',{after:40}));
kids.push(P([run('Mua vải an toàn (conformal), kiểm định chéo lồng trên 400 bộ: ',{b:true}),run('chấp nhận 5% đơn bị thiếu vải thì mua dư chỉ +1,1% so với nhu cầu, trong khi quy tắc "luôn trừ 1 kit/tấm" đạt 0% thiếu nhưng dư +8,9%. Tức đánh đổi đo được: nới 5% rủi ro thiếu để giảm khoảng 8 điểm % vải mua dư. Dự báo không thay thế marker thật khi chốt lệnh cắt: baseline đã mạnh và Ridge chỉ cải thiện khiêm tốn (~0,5 điểm % sai số vải/kit). Kết quả trên tập kiểm tra mới fresh150 chưa có, đang chờ.')]));

kids.push(H('5. Rủi ro và giả định'));
[
 'Chưa so sánh với phần mềm CAD thương mại (Gerber, Lectra, Optitex...). "Truyền thống" trong báo cáo là cài đặt do nhóm tự viết; mức tiết kiệm so với CAD thương mại có thể thấp hơn.',
 'Mẫu đo nhỏ: 30 bộ rập, một seed, một máy. Nhiễu giữa các seed khoảng 0,5 điểm n/UB, cùng cỡ chênh lệch giữa nhiều cấu hình.',
 'Ràng buộc grain, mix size, vải có hoa văn/sọc, các quy tắc nội bộ xưởng (khoảng cách giữa rập, lề, hướng vải) chưa được kiểm tra toàn diện; dữ liệu thật của xưởng cần thiết.',
 'Tiết kiệm trên mỗi kit khi nhân với toàn bộ lượng vải là lạc quan: một phần vải hao nằm ngoài layout (đầu cây, đầu bàn, chênh lệch chiều dài tấm 6 m và marker thật).',
 'Mọi đơn giá, sản lượng, giá máy, công suất, nhân công là giả định minh họa; biểu giá điện có hiệu lực 10/5/2025 và có thể đã đổi.',
 'Phần mềm là mã nguồn mở, không có SLA; cần người phụ trách vận hành và quy trình xuất DXF vào máy cắt của xưởng.',
].forEach(t=>kids.push(B(t)));

kids.push(H('6. Đề xuất pilot 2 đến 4 tuần'));
kids.push(P('Mục tiêu: kiểm chứng s và các giả định vận hành trên dữ liệu thật trước khi cam kết. Thiết kế: lấy 30 đến 100 mã hàng thực của xưởng; mỗi mã chạy song song hai đường (quy trình hiện tại của planner và KAS), cùng tập rập, cùng vải, cùng ràng buộc; planner chốt marker như thường lệ, KAS chỉ chạy bóng (shadow mode) tuần 1 đến 2, rồi dùng thật một phần đơn ở tuần 3 đến 4.'));
kids.push(T([
 ['KPI','Cách đo','Ngưỡng thành công đề xuất (cần xưởng đồng ý)'],
 ['Vải/kit','Chiều dài marker / số kit, so cặp từng mã','Giảm có ý nghĩa so với quy trình hiện tại; mục tiêu đo là khoảng s 2,9% đến 5,5%'],
 ['Tỉ lệ thiếu vải','Số đơn phải bù vải / tổng đơn, khi dùng dự báo','≤ 5% với quy tắc conformal; không cao hơn hiện trạng'],
 ['Sai số dự báo','|vải dự báo - vải marker thật| / thật','≤ 2% trung bình'],
 ['Thời gian planner','Phút/marker, phút lập kế hoạch/đơn','Giảm; ghi lại thời gian chuẩn bị dữ liệu'],
 ['Tính hợp lệ','Marker xuất DXF cắt được, không chồng lấn, đúng grain','100% marker hợp lệ'],
],[2000,3400,4200]));
kids.push(P('',{after:40}));
kids.push(P('Sau pilot, thay s, V, P, thời gian nhân sự bằng số đo thật vào công thức mục 3 để có ROI cuối cùng.'));

kids.push(H('Nguồn tham khảo bên ngoài'));
[
 '[S1] Cổng thông tin Bộ Công Thương, "Điều chỉnh giá bán lẻ điện bình quân từ ngày 10/5/2025": giá bán lẻ điện bình quân 2.204,0655 đ/kWh, Quyết định 1279/QĐ-BCT ngày 09/5/2025. https://moit.gov.vn/tin-tuc/phat-trien-nang-luong/dieu-chinh-gia-ban-le-dien-binh-quan-tu-ngay-10-5-2025.html (truy cập 16/12/2026).',
 '[S2] Toàn văn QĐ 1279/QĐ-BCT: giá sản xuất <6 kV giờ bình thường 1.987 đ/kWh; kinh doanh <6 kV giờ bình thường 3.152 đ/kWh (chưa VAT). https://luatvietnam.vn/dien-luc/quyet-dinh-1279-qd-bct-cua-bo-cong-thuong-quy-dinh-ve-gia-ban-dien-399752-d1.html và https://hethongphapluat.com/decision-no-1279-qd-bct-dated-may-09-2025-on-electricity-prices.html (truy cập 16/12/2026). Chưa kiểm tra được trang EVN chính thức (trang tìm được không chứa biểu giá).',
 '[S3] Microsoft Azure Retail Prices API, Virtual Machines FSv2 Series, Standard_F8s_v2, Linux, southeastasia, Consumption: 0,392 USD/giờ. https://prices.azure.com/api/retail/prices (truy vấn ngày 16/12/2026).',
].forEach(t=>kids.push(P(t,{size:16,after:50})));
kids.push(P('Giá AWS EC2 và thông số công suất Intel không truy xuất được trong phiên làm việc nên không dùng; công suất 30 đến 65 W là giả định. Script tính: experiments/business/cost_model.py.',{size:16,i:true}));

const doc=new Document({styles:{default:{document:{run:{font:F,size:20}}}},sections:[{properties:{page:{size:{width:11906,height:16838},margin:{top:1000,bottom:900,left:1150,right:1150}}},
 footers:{default:new Footer({children:[new Paragraph({alignment:AlignmentType.CENTER,children:[run('KAS-AI: chi phí vận hành và ROI | trang ',{size:15}),new TextRun({children:[PageNumber.CURRENT],font:F,size:15})]})]})},children:kids}]});
Packer.toBuffer(doc).then(b=>fs.writeFileSync('KAS-AI_chi_phi_van_hanh.docx',b));
