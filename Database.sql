-- Tabel Admin
CREATE TABLE admin (
    admin_id SERIAL PRIMARY KEY,
    email VARCHAR(100) UNIQUE NOT NULL,
    password VARCHAR(100) NOT NULL
);

-- Tabel User (Investor)
CREATE TABLE users (
    user_id SERIAL PRIMARY KEY,
    nama VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password VARCHAR(100) NOT NULL
);

-- Tabel Prediksi
CREATE TABLE prediksi (
    prediksi_id SERIAL PRIMARY KEY,
    user_id INT REFERENCES users(user_id) ON DELETE CASCADE,
    tanggal_input DATE DEFAULT CURRENT_DATE,
    periode INT,
    hasil_prediksi FLOAT,
    harga_aktual FLOAT,
    akurasi FLOAT
);

-- Tabel Riwayat Prediksi
CREATE TABLE riwayat_prediksi (
    riwayat_id SERIAL PRIMARY KEY,
    user_id INT REFERENCES users(user_id) ON DELETE CASCADE,
    prediksi_id INT REFERENCES prediksi(prediksi_id) ON DELETE CASCADE,
    waktu_simpan TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
