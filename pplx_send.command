#!/bin/zsh
cd /Users/mac/scripts
./perplexity_chat.py -t 'https://www.perplexity.ai/session/062212d9-399b-49f3-9035-a73029051871' -m 'Tolong tinjau isi lampiran: Subbab 3.5.6 Skenario Pengujian dari skripsi saya. Fokus pada dasar laju, replikasi prosedur, dan konsistensi antara tabel dan narasi.' -f subbab_3_5_6.txt --timeout 120 > pplx_out.txt 2>&1
echo "DONE exit=$?" >> pplx_out.txt
