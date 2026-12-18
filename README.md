# Hệ thống phát hiện và theo dõi người bằng radar UWB đa tĩnh

**Sinh viên thực hiện: Trần Trung Kiên**  
Đồ án tốt nghiệp – U-FusePF  
Phiên bản phần mềm: 6.3

## 1. Giới thiệu

Hệ thống sử dụng bốn thiết bị ESP32–DW1000 (ID 0, 1, 2 và 4) để định vị có Tag hoặc phát hiện và theo dõi chuyển động không cần Tag. Phần mềm gồm firmware, giao diện điều khiển trên trình duyệt, dịch vụ suy luận JavaScript và quy trình nghiên cứu U-FusePF bằng Python/PyTorch.

Trong nghiên cứu Passive, mỗi đường truyền giữa hai node cố định cung cấp hồ sơ đáp ứng xung kênh (Channel Impulse Response, CIR). Hai mạng CNN ước lượng thời gian truyền từ CIR và phương sai tín hiệu. Mạng hợp nhất độ tin cậy kết hợp hai ước lượng, xác định độ bất định và truyền thông tin này đến bộ lọc hạt (Particle Filter, PF). Phương pháp sử dụng sáu cặp đường truyền của bốn node; khi thiếu dữ liệu, cần kiểm tra điều kiện hình học và độ mới của phép đo trước khi hiển thị vị trí.

### Các chế độ vận hành

| Chế độ | Bố trí | Phương thức |
|---|---|---|
| Mode 1 – Active | 3 Anchor cố định, 1 Tag di động | Định vị 2D bằng TWR; trang Active mặc định dùng khoảng cách đo trực tiếp, không yêu cầu CNN/CIR |
| Mode 2 – Passive | 4 node cố định | Radar đa tĩnh, CIR; có phương pháp hình học dự phòng và phương pháp CNN/PF trong Developer Mode |
| Mode 3 – Sensing | 4 node cố định | Phát hiện vùng từ tín hiệu thu một chiều |
| Mode 4 – Sensing | 4 node cố định | Giám sát biến đổi tín hiệu giữa các node |
| Mode 5 – Fixed Tag (mặc định firmware) | 3 Anchor và 1 Tag đều cố định | Ước lượng vùng/vị trí chuyển động từ biến đổi TWR và thông số vô tuyến; không cần người mang Tag |

Mode 3–5 là các chế độ phát hiện chuyển động thực nghiệm, không đồng nghĩa với độ chính xác định vị chuẩn của Mode 1. Nền phải được hiệu chuẩn theo đúng bố trí. Không sử dụng hệ thống làm thiết bị giám sát an toàn trọng yếu.

## 2. Cấu trúc nguồn

```text
UWB-main/
├── README.md                          # Hướng dẫn duy nhất
├── esp/                               # Firmware ESP32, driver DW1000 và kiểm thử host
│   ├── anchor0/ anchor1/ anchor2/ tag/
│   └── tests/
├── web/                               # Giao diện, API JS, cấu hình và trọng số
│   ├── public/                        # HTML, CSS, JavaScript
│   ├── api/  lib/  weights/  tests/
│   ├── local.mjs
│   └── vercel.json
├── python_training/
│   ├── COLAB_FOUR_UWB_SIMULATION.ipynb  # Mô phỏng độc lập trên Colab
│   ├── COLAB_TRAINING.ipynb             # Huấn luyện từ ZIP này trên Colab
│   ├── simulate_four_uwb.py
│   ├── simulation_config.json
│   ├── train_reference.py              # Passive CNN + U-FusePF
│   ├── prepare_active_valencia.py
│   ├── train_active_cnn.py
│   ├── export_js.py
│   ├── cloud/                          # Các cell chạy từ Git, tùy chọn
│   └── reference/                      # Mã nghiên cứu, cấu hình, dữ liệu demo
└── tests/run_checks.sh
```

Các ghi chú cập nhật phiên bản đã được hợp nhất vào hướng dẫn này. Các giấy phép thư viện DW1000 và tài liệu kỹ thuật nghiên cứu được giữ dưới dạng TXT/BIB nhằm bảo toàn nguồn tham khảo.

## 3. Cài đặt và vận hành giao diện

### 3.1. Yêu cầu

- Node.js 22.x (khuyến nghị 22.16 trở lên) và npm.
- Python 3.10 trở lên; môi trường ảo riêng cho nghiên cứu. GPU CUDA khuyến nghị cho nhiều epoch và seed.
- Arduino IDE hoặc Arduino CLI, ESP32 board package của Espressif Systems; bốn ESP32–DW1000.
- Chrome phiên bản gần đây; máy tính và các ESP32 cùng mạng LAN không bật client isolation.

Giải nén ZIP vào một thư mục riêng. Mọi lệnh ở các phần sau chạy từ thư mục gốc này trừ khi có chỉ dẫn khác.

### 3.2. Chạy cục bộ

```bash
cd web
npm start
```

Truy cập **http://localhost:8000/demo.html** để mở màn hình tổng quan. Không cần cài npm dependencies hoặc Python cho dịch vụ JavaScript chính. Giao diện có thể mở và xem các thiết lập ngay cả khi chưa có ESP32; theo dõi trực tiếp cần phần cứng và phép đo hợp lệ.

- **Normal Mode:** điều khiển cơ bản, bản đồ, trạng thái, hiệu chuẩn và khử nhiễu.
- **Developer Mode:** thông số phương pháp, nhật ký, kết nối, chẩn đoán radio và Replay.
- Chọn **Thiết bị**, nhập bốn IP thực tế, chọn vai trò Tag khi cần; áp dụng Mode. Chờ cả bốn node trả về vai trò đúng trước khi mở màn hình theo dõi.

### 3.3. Triển khai Vercel (tùy chọn)

Đẩy mã nguồn lên repository Git riêng. Trong Vercel chọn Framework Other, Root Directory `web`, Node.js 22.x, không đặt Build/Install Command, Output Directory `public`. Cấu hình đã có tại `web/vercel.json`. Sửa `WEB_ORIGIN` trong bốn firmware để khớp chính xác URL triển khai; kiểm tra cả `active.cpp` và `firmware.cpp`.

Trình duyệt truy cập ESP32 qua LAN và gửi đầu vào đã tiền xử lý đến API triển khai để suy luận khi sử dụng phương pháp máy học. Vercel không trực tiếp truy cập IP LAN. Chỉ cho phép quyền Local Network Access khi sử dụng mạng tin cậy. Không chuyển tiếp cổng ESP32 ra Internet; API thiết bị hiện không xác thực. Sử dụng một tab điều khiển radio duy nhất.

### 3.4. Cấu hình firmware và vị trí

Mỗi thư mục sketch chứa driver DW1000 cần thiết. Trong cả `firmware.cpp` và `active.cpp` của từng thư mục, thay `YOUR_WIFI_SSID` và `YOUR_WIFI_PASSWORD` bằng thông tin Wi-Fi thực tế trước khi biên dịch, nạp chương trình. Không đưa mật khẩu thật lên Git công khai. Địa chỉ triển khai cũ có thể được thay bằng URL riêng; firmware cũng cho phép localhost:8000.

| Sketch | ID |
|---|---:|
| esp/anchor0/anchor0.ino | 0 |
| esp/anchor1/anchor1.ino | 1 |
| esp/anchor2/anchor2.ino | 2 |
| esp/tag/tag.ino | 4 |

| Kết nối | GPIO |
|---|---:|
| DW1000 RESET / IRQ / CS | 25 / 34 / 27 |
| OLED SDA / SCL | 21 / 22 |
| SPI SCK / MISO / MOSI (ESP32 thông dụng) | 18 / 19 / 23 |

Mở từng sketch trong Arduino IDE, giữ nguyên thư mục `src/`, chọn board và cổng tương ứng, Upload; xem Serial Monitor ở 115200 baud. Kiểm tra `http://<IP-thiết-bị>/health`. ID thực tế, thông số radio và vai trò lưu trong bộ nhớ phải đúng với cấu hình UI.

Đối với Passive, cố định bốn node theo thứ tự 0, 1, 2, 4, khai báo tọa độ (m) và giới hạn phòng tại `web/passive_geometry.json` cho backend; kiểm tra thiết lập hình học của phiên trên UI. Tránh bố trí ba node thẳng hàng hoặc hai node trùng nhau. Mode 1 bố trí ba Anchor tạo thành tam giác, Tag di động. Dừng các phiên trước khi đổi Mode. Khi đổi hình học hoặc vị trí, hiệu chuẩn nền lại và xác nhận thông số.

Trong Mode 2, giữ phòng trống khi hiệu chuẩn nền; kiểm tra chất lượng CIR theo từng link. Mode 5 cần hiệu chuẩn nền với môi trường ổn định (30 giây trong quy trình phiên). Nếu không đủ dữ liệu, xử lý kết nối hoặc radio thay vì diễn giải vị trí cũ là một phép đo mới.

## 4. Huấn luyện Python và tái lập kết quả

### 4.1. Cài đặt môi trường

Từ thư mục gốc:

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r python_training/reference/requirements.txt requests gdown
```

Các tập dữ liệu đo cần Internet khi tải lần đầu. Giữ nguyên cache, cấu hình, phiên bản thư viện và SHA-256 dữ liệu để tái lập. Notebook `python_training/COLAB_TRAINING.ipynb` hỗ trợ chọn từng thí nghiệm, sử dụng chính ZIP này, tự lưu kết quả và môi trường. Trên Colab, chọn Runtime → Change runtime type → GPU nếu huấn luyện CNN; chạy CPU cho kiểm tra ngắn và mô phỏng.

### 4.2. Kiểm tra pipeline Passive với dữ liệu mô phỏng

```bash
python python_training/train_reference.py quick-run
```

Cấu hình `reference/configs/quick.yaml`: case 1, seed 11, 8 epoch, batch 64, input length 256. Kết quả trong `python_training/reference/results/quick/`. Dữ liệu `uwb_demo_input.mat` là **synthetic**. Chạy toàn bộ thí nghiệm synthetic, gồm nhiều case, seed và kịch bản nhiễu bằng:

```bash
python python_training/train_reference.py full
```

Cấu hình `full.yaml`: ba case, seed 11, 22, 33, 44, 55; 40 epoch và các kịch bản LOS, NLOS1, NLOS2, outlier, dropout. Đây là thí nghiệm phát triển/đánh giá độ bền trên dữ liệu demo, không phải số liệu đo từ phòng thật.

### 4.3. Passive – dữ liệu đo ETH Zurich

Nguồn: Anton Ledergerber, ETH Zurich, DOI [10.3929/ethz-b-000397625](https://doi.org/10.3929/ethz-b-000397625). Nhánh này sử dụng CIR và motion capture đo thực; không thay thế dữ liệu đo bằng dữ liệu synthetic khi tải thất bại.

Kiểm tra tiền xử lý và chạy rút gọn (tách thành hai lệnh nếu cần):

```bash
python python_training/reference/scripts/run_eth_measured.py --cache runs/cache/eth --output runs/eth_check --prepare-only
python python_training/reference/scripts/run_eth_measured.py --cache runs/cache/eth --output runs/eth_short --epochs 1 --cases 1 --seeds 11
```

Tái lập cấu hình đầy đủ:

```bash
python python_training/reference/scripts/run_eth_measured.py --cache runs/cache/eth --output runs/eth --epochs 50 --batch-size 128 --cases 1 2 3 --seeds 11 22 33 --window 0.1 --min-packets 5 --export-js --export-replay
```

Dữ liệu được tổng hợp theo cửa sổ 100 ms, ghép tín hiệu hai hướng, sử dụng mốc nền được xác định trong nguồn đo (không phải xác nhận là phòng trống) và nhãn tọa độ từ Vicon. ToF mục tiêu suy từ hình học đa tĩnh. Phân chia theo đoạn quỹ đạo, không dùng test làm dữ liệu chọn checkpoint. Các seed lặp trên cùng recording không phải các đối tượng thí nghiệm độc lập.

### 4.4. Passive – hai bộ dữ liệu đo độc lập

```bash
python python_training/reference/scripts/run_paper_passive.py --cache runs/cache/paper --output runs/paper --epochs 50 --batch-size 128 --cases 1 2 3 --seeds 11 22 33 --extended
```

Runner tải ETH và Bristol, kiểm tra schema/dung lượng, huấn luyện lại trên từng bộ theo cùng thiết lập, xuất bảng so sánh, ablation và phân tích độ nhạy. Thêm `--training-sweep` để huấn luyện lại các cấu hình batch size và learning rate (tốn thêm thời gian). Thêm `--prepare-only` nếu chỉ kiểm tra dữ liệu. Để tái lập đường tiền xử lý Li 2022 từ dữ liệu tác giả, dùng `run_li2022_measured.py --cache runs/cache/li --output runs/li --epochs 50 --cases 1 2 3 --seeds 11 22 33`; đây là cùng thực nghiệm ETH, không được tính là bộ vật lý độc lập thứ ba.

### 4.5. Active CNN – dữ liệu đo Valencia

Dữ liệu DW1000 Valencia: DOI [10.5281/zenodo.22690295](https://doi.org/10.5281/zenodo.22690295). Tập tin gốc được xác minh bằng MD5 trong mã tải dữ liệu. Chuyển đổi dữ liệu thành JSONL có phân tách theo vị trí và giới hạn cửa sổ trên mỗi anchor:

```bash
python python_training/prepare_active_valencia.py --cache runs/cache/valencia --output runs/valencia/active.jsonl --max-windows 1000
python python_training/train_active_cnn.py --data runs/valencia/active.jsonl --output runs/valencia/weights_seed11 --source valencia --epochs 50 --batch-size 128 --seed 11
```

Lặp với seed 22 và 33 nếu cần đánh giá nhiều seed; dùng thư mục đầu ra riêng. Chỉ số test ở `report.json` đánh giá hiệu chỉnh khoảng cách trên dữ liệu giữ lại; không diễn giải là sai số quỹ đạo 2D. Mode 1 hiện sử dụng TWR trực tiếp ở giao diện vận hành; Active CNN là nhánh nghiên cứu/API.

### 4.6. Kết quả, checkpoint và xuất web

| Artifact | Ý nghĩa |
|---|---|
| `resolved_config.json` | Cấu hình thực thi Passive |
| `results_raw.csv`, `results_summary.csv` | Số liệu từng lần chạy và tổng hợp |
| `statistical_tests.csv`, `figures/` | So sánh, quỹ đạo, CDF và biểu đồ |
| `dataset_audit.json`, `*.audit.json` | Nguồn dữ liệu, tiền xử lý và mẫu hợp lệ |
| `checkpoints/caseN_seedM/` | CNN CIR, CNN variance và U-FusePF |
| `model.json`, `manifest.json` | Trọng số, provenance và SHA-256 |
| `report.json` (Active) | Chỉ số kiểm tra, split, seed và fingerprint |

Xuất trọng số Passive từ checkpoint của một lần chạy đo thật:

```bash
python python_training/export_js.py runs/eth/checkpoints/case1_seed11 --provenance measured --output runs/eth/web_weights
```

Sau khi kiểm tra tương thích tiền xử lý với firmware và dữ liệu địa phương, sao chép **cả model.json và manifest.json** từ thư mục xuất sang `web/weights/js/`. Với Active CNN, cặp tệp tương ứng nằm ở `runs/valencia/weights_seed11/` và đích là `web/weights/active_cnn/`. Khởi động lại Node hoặc redeploy Vercel. API `/api/track` và `/api/active-track` cung cấp thông tin sẵn sàng. Chỉ dùng `--provenance synthetic` khi xuất từ quick/full synthetic; backend mặc định không chấp nhận synthetic weights (chỉ bật ALLOW_SYNTHETIC=1 cho kiểm thử có nhãn).

Cặp model/manifest đo thực có trong ZIP nguồn được giữ nguyên, checksum khớp; không kèm đủ checkpoint và log để xác minh độc lập toàn bộ quá trình huấn luyện của các trọng số cũ. Muốn tái lập kết quả mới, cần chạy pipeline và lưu artifact như trên. Không ghi đè trọng số đang hoạt động trước khi đánh giá mô hình mới.

## 5. Mô phỏng vị trí bốn UWB trên Google Colab

Mô phỏng hình học độc lập cho bốn node **cố định**, không phụ thuộc ESP32 hay quyền tải dữ liệu đo, không cần GPU hoặc huấn luyện CNN.

1. Mở Google Colab, chọn File → Upload notebook, tải `python_training/COLAB_FOUR_UWB_SIMULATION.ipynb`.
2. Tại ô **Thiết lập phòng và vị trí 4 UWB**, nhập chiều rộng, chiều dài phòng, tọa độ x,y (m) của từng node 0, 1, 2, 4. Ví dụ: phòng 6 × 4 m, các node tại (0,0), (6,0), (6,4), (0,4). Có thể chọn bất kỳ vị trí hợp lệ nào trong phòng; tránh trùng điểm và mọi bộ ba thẳng hàng.
3. Chọn số frame, seed, nhiễu ns, xác suất NLoS, độ lệch NLoS trung bình, tỷ lệ mất mẫu và thời lượng.
4. Chọn Runtime → Run all. Notebook vẽ sơ đồ bốn node/sáu link, quỹ đạo chuẩn và ước lượng, sai số theo thời gian và tải ZIP kết quả.

Mô hình ToF: t_ij(x) = (||x − a_i|| + ||x − a_j||)/c, với c = 0,299792458 m/ns. Bộ giải dùng lưới khởi tạo và bình phương tối thiểu robust (soft L1), không dùng nhãn thật trong bước ước lượng. Bỏ qua frame nếu có ít hơn ba link hợp lệ hoặc Jacobian thiếu hạng. Quỹ đạo chuẩn hình số 8 được sinh theo kích thước phòng; mô phỏng chỉ giả định mặt phẳng 2D và một mục tiêu.

Chạy cùng thuật toán trên máy cá nhân:

```bash
python -m pip install numpy scipy matplotlib
python python_training/simulate_four_uwb.py --config python_training/simulation_config.json --output runs/simulation
```

Sửa `simulation_config.json` để thay bố trí. Đầu ra gồm `config.json`, `trajectory.csv`, `links.csv`, `metrics.json`, `simulation.png` và ZIP. Với seed 42 và cấu hình mặc định, kiểm tra phần mềm trong môi trường bàn giao ghi nhận 120/120 frame có ước lượng, RMSE 0,1556 m, MAE 0,0956 m và P90 0,1601 m. Các sai số là **kết quả mô phỏng** của thuật toán hình học, không phải số liệu đo hoặc kết quả CNN U-FusePF; có thể thay đổi nhỏ theo phiên bản thư viện.

## 6. Quy trình kiểm chứng

- Ghi lại mã nguồn (commit hoặc checksum ZIP), Python/CUDA, thiết bị, `pip freeze`, seed, cấu hình và dấu vân tay dữ liệu.
- Khi dùng cùng nguồn, cùng cách phân chia, cùng seed và cùng cấu hình, so sánh số dòng, phương pháp, RMSE, MAE, P90, coverage; GPU khác có thể gây sai khác số nhỏ.
- Không thay đổi số liệu test để chọn hyperparameter. Không gộp kết quả synthetic với measured. Mất frame cần báo coverage thay vì bỏ qua không ghi nhận.
- So sánh với cấu hình tương ứng từ bảng đầu ra, không chỉ so sánh số RMSE khi khác dataset, preprocessing hoặc phương pháp.

Chạy kiểm thử:

```bash
cd web
npm test
cd ..
python -m unittest discover -s python_training -p test_simulate_four_uwb.py
bash tests/run_checks.sh
```

Lệnh cuối yêu cầu đầy đủ phụ thuộc Python, Node 22 và Bash; trong Windows có thể dùng WSL. Để kiểm tra biên dịch firmware, cài board package và arduino-cli, sau đó đặt `COMPILE_ESP=1` và `ESP_FQBN` theo board thật trước khi chạy `tests/run_checks.sh`.

**Kiểm tra bản bàn giao:** 215/215 web tests và 4/4 kiểm thử mô phỏng đạt; 15 tuyến giao diện/tài nguyên/API trên Node cục bộ trả HTTP 200; mã notebook mô phỏng đã chạy từ đầu đến cuối trong môi trường Python cục bộ. Chưa chạy lại huấn luyện dữ liệu đo, Google Colab thực tế, kiểm tra RF trên ESP32 hoặc xác nhận độ chính xác vật lý. Giao diện được kiểm tra mã và tuyến HTTP; chưa xác nhận hiển thị bằng trình duyệt thực tế.

## 7. Tài liệu tham khảo

- C. Li và cộng sự, *Multi-Static UWB Radar-based Passive Human Tracking Using COTS Devices*, IEEE AWPL, 2022. DOI [10.1109/LAWP.2022.3141869](https://doi.org/10.1109/LAWP.2022.3141869).
- A. Ledergerber và R. D'Andrea, *A Multi-Static Radar Network with Ultra-Wideband Radio-Equipped Devices*, Sensors, 2020. DOI [10.3390/s20061599](https://doi.org/10.3390/s20061599).
- K. Bregar và M. Mohorčič, *Improving Indoor Localization Using Convolutional Neural Networks on Computationally Restricted Devices*, IEEE Access, 2018. DOI [10.1109/ACCESS.2018.2817800](https://doi.org/10.1109/ACCESS.2018.2817800).
- Thư mục `python_training/reference/docs/` lưu nội dung phương pháp, định dạng dữ liệu và protocol gốc dưới dạng TXT/BIB. Thư viện DW1000 được phân phối cùng giấy phép Apache 2.0 trong mỗi thư mục sketch.
