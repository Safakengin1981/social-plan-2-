# SocialPlan 5.9 — Güvenli dağıtım

- Çalışan 5.8 Render servisine ve verilerine dokunmayın.
- Bu dal, veri/medya/sır içermeyen 5.9 kaynak arşivinden kurulmuştur; Docker doğrudan kaynak dosyalarını kullanır.
- Testlerde geçici örnek veritabanı kullanılır. GitHub Actions testleri otomatik çalıştırır; dağıtım yapmaz.
- Ayrı ücretsiz test ortamı varsa yalnızca örnek veri kullanın. Ücretsiz Render dosya sistemi kalıcı değildir. Ücretli kalıcı disk için ayrıca maliyet onayı gerekir.
- Canlı geçişten önce doğrulanmış yedek/geri yükleme, Render disk kalıcılığı ve yeniden başlatma, giriş, işletme izolasyonu, gönderi ve onay akışı kontrol edilmelidir.
- Instagram gerçek hesap bağlantısı ve yayınlama doğrulanmadı. Gerçek Meta kimlik bilgileri eklenmeden ve açık canlı geçiş onayı alınmadan yayın yapılmamalıdır.
