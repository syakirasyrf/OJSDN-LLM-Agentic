# OJAN — Leaf-Spine 6-Node Starter Lab

**Cakupan paket ini: Topologi 4 router FRR + 2 client Alpine, eBGP, verifikasi reachability, dan demo rollback awal.** Paket **belum** mengimplementasikan LLM/Ollama, telemetry gNMI/OpenConfig, node vendor lain, iperf3/tc-netem, atau harness 100 intent × 30 run. Jangan menyebutnya implementasi lengkap topik asli.

## Simpan lab lama

Proyek dua-router sebelumnya ada di `~/intent-rollback`. **Jangan hapus folder itu.** Lab baru menggunakan nama lain: `ojan-fabric`.

## Instalasi dari ZIP

Ekstrak direktori `ojan-fabric-6node` ke home Ubuntu (`~/ojan-fabric-6node`) memakai File Explorer (`explorer.exe .`) atau `unzip` dari folder Downloads. Jalankan perintah berikut di Ubuntu setelah folder tersedia:

```bash
cd ~/ojan-fabric-6node
sudo containerlab deploy -t fabric.clab.yml
sudo containerlab inspect -t fabric.clab.yml
```

## Uji

```bash
sudo docker exec clab-ojan-fabric-leaf1 vtysh -c 'show bgp summary'
sudo docker exec clab-ojan-fabric-leaf1 vtysh -c 'show ip route bgp'
sudo docker exec clab-ojan-fabric-client1 ping -c 4 192.168.20.10
sudo python3 verify.py
```

Tunggu kedua BGP peer leaf1 menuju spine1 dan spine2 Established, lalu client1 berhasil ping client2. Jika `ip route`/`ip addr` pada Alpine gagal saat deploy, lihat `sudo containerlab deploy` output, jangan langsung jalankan `rollback_demo.py`.

## Demo rollback (setelah seluruh pemeriksaan PASS)

```bash
sudo python3 rollback_demo.py
sudo python3 verify.py
```

Perintah tersebut sengaja mencabut lalu mengembalikan iklan jaringan client2 dari leaf2. **Tidak menggunakan write memory** dan hanya mengubah konfigurasi runtime. Ada langkah `finally` yang mencoba memulihkan konfigurasi; jika ada error atau skrip dimatikan paksa, periksa kondisi jaringan dan pulihkan secara manual.

## Catatan penting

- Image router `quay.io/frrouting/frr:containerlab-10.7.1` sesuai dokumentasi resmi Containerlab. Alpine dipakai untuk traffic clients.
- Pada simulasi ini, spine AS 65001/65002, leaf AS 65101/65102; tidak ada router vendor kedua (meskipun judul rancangan asli menyebut multi-vendor).
- Opsi `no bgp ebgp-requires-policy` hanya untuk lab tertutup; jaringan produksi memerlukan filter BGP.
- Untuk eksperimen yang deterministik, gunakan `sudo containerlab redeploy -t fabric.clab.yml` jika container berhenti dan `eth1` hilang; jangan hanya `docker start`.
- Verifikasi yang ditulis di sini memakai FRR CLI, bukan gNMI. Tahap telemetry gNMI perlu desain adaptor/implementasi yang dibuktikan terlebih dahulu, tidak otomatis ada pada image FRR standar.
- Topologi ini merupakan implementasi awal dari struktur 6 node pada dokumen TOPIK 01, **belum tervalidasi lewat deployment pada laptop pengguna**.

## Tahapan selanjutnya agar sesuai blueprint

1. Validasi 4 eBGP links dan reachability antar client; simulasi putus 1 uplink, pastikan jalur alternatif masih ada.
2. Integrasi perubahan konfigurasi dari tujuan natural language dengan Ollama/LLM lokal, plus schema validation dan dry-run. Model 8B q4 berat untuk laptop 16GB; uji kemampuan hardware lebih dulu.
3. Integrasi streaming telemetry. FRR mgmtd native interface berbeda dari gNMI. Evaluasi implementasi gNMI proxy/adaptor atau router target lain yang memang mendukungnya.
4. Generator skenario: ≥100 intent, traffic iperf3 100–500Mbps, impairments netem, dan 30 kali ulangan sesuai desain awal (sesuaikan kemampuan host).
5. Kumpulkan data: translation latency, syntax/semantic errors, policy verification, convergence/downtime. P95 dan P99 tidak stabil dengan sedikit pengulangan.
6. Pembanding static playbook / rule-based translator dan laporan.
