STOCK SCANNER: ek baar setup, phir roz apne aap (10-15 minute, free)
=====================================================================
Ye robot Somvar-Shukrvar shaam 5 baje (market band hone ke baad) NSE aur BSE ke sab stocks scan karke
aapki website update kar deta hai. Aapko sirf link kholna hai.

1) github.com par free account banao.
2) "New repository" dabao. Naam: stock-scanner. "Public" chuno. Create karo.
3) "uploading an existing file" se is zip ke andar ki ye files upload karo: scanner.py aur docs folder
   (docs ke andar index.html, data.json, manifest.json, icon.svg).
4) Workflow file: Add file > Create new file. Naam mein ye likho (slash ke saath folder ban jayega):
       .github/workflows/daily.yml
   zip ki daily.yml file ka poora text copy karke paste karo. Commit karo.
5) Settings > Pages > "Deploy from a branch" > Branch: main, Folder: /docs > Save.
6) Actions tab > "Daily scan" > "Run workflow". 5-10 minute mein pehla asli data aa jayega.
7) Aapka link: https://AAPKA-USERNAME.github.io/stock-scanner/
   Phone mein kholo > browser menu > "Add to Home screen". Ab ye app jaisa khulega.

Is zip mein docs/data.json TEST data hai (nakli). Pehli Run ke baad asli data se replace ho jayega.

Dhyan do:
- Data Yahoo Finance se aata hai (free). Kabhi kabhi wo atak jata hai; agle din apne aap theek ho jata hai.
- Agar 2 mahine baad updates ruk jayen, Actions mein "Run workflow" ek baar dabao.
- Ab NSE ke saare stocks aur sirf-BSE wali companies bhi scan hoti hain (jo dono par hain wo ek hi baar aati hain).
  Roz ka scan ab 30-90 minute leta hai (5000+ stocks), isliye data shaam 6-6:30 tak aata hai.
  Bahut kam traded stocks (Rs 1 crore/din se kam) apne aap hat jaate hain, wo risky hote hain.
- Agar BSE ki list GitHub ke server par block ho jaye (Actions log mein "BSE list nahi mili" dikhega), to
  bseindia.com se "List of Scrips" CSV download karke uska naam bse_list.csv rakho (columns: SCRIP_CD, scrip_id, ISIN_NUMBER)
  aur use scanner.py ke saath upload kar do. Script usse khud padh lega.
