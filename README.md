# 🎬 Tool បកប្រែរឿងនិយាយខ្មែរសំឡេង AI (Streamlit + GitHub + Gemini)

កម្មវិធីបកប្រែរឿងភាគ/វីដេអូ ទៅជា **សំឡេងនិយាយខ្មែរ AI** ដោយស្វ័យប្រវត្តិ ដែលរចនាឡើងសម្រាប់ប្រើប្រាស់លើ **ទូរស័ព្ទដៃ** តាមរយៈ **GitHub + Streamlit Community Cloud** ដោយប្រើ **Gemini API** និង **ជីមីណាយឆាត**។

## ✨ មុខងារពិសេសៗ
- **🎬 បកប្រែរឿង & បំបែកតួអង្គស្វ័យប្រវត្តិ៖** ប្រើ `gemini-4-hydrogen` / `gemini-3.8-flash` ដើម្បីស្តាប់សំឡេងដើម បំបែកតួអង្គប្រុស-ស្រី (`M1`, `M2`, `M3`, `F1`, `F2`, `F3`, `N`) និងបកប្រែជាពាក្យសន្ទនាខ្មែរធម្មជាតិ តាមវិនាទីជាក់លាក់ (Decimal Timestamps)។
- **🎙️ សំឡេង AI ខ្មែរច្រើនតួអង្គ (២ ជម្រើស)៖**
  1. **⚡ Edge-TTS ឥតគិតថ្លៃ៖** កែសម្រួលសំឡេង ៦+ តួអង្គ (ប្រុសឯក, ប្រុសធ្ងន់, ប្រុសក្មេង, ស្រីឯក, ស្រីកាច/ខ្ពស់, ស្រីចាស់/សុភាព) លឿន និងគ្មានដែនកំណត់។
  2. **🌟 Gemini 3.8 Flash TTS (`gemini-3.8-flash-tts`)៖** សំឡេង AI ធម្មជាតិ មានមនោសញ្ចេតនា (មានប្រព័ន្ធប្តូរទៅ Edge-TTS ស្វ័យប្រវត្តិបើជាប់ Quota)។
- **🎛️ លាយសំឡេងជាមួយ FFmpeg (រក្សា RAM ទាប)៖** បន្ថយសំឡេងដើម (BGM) តាមចិត្ត ពន្លឿនសំឡេងខ្មែរដោយស្វ័យប្រវត្តិបើប្រយោគវែងជាងវិនាទី និង Render MP4 ដោយមិនខូចគុណភាពរូបភាព (`-c:v copy`)។
- **📝 ផ្ទាំងកែស្គ្រីប & ដូរតួអង្គ៖** អាចកែពាក្យខ្មែរ ឬប្តូរតួប្រុស-ស្រី ហើយទាញយក `.SRT` ឬបង្កើតសំឡេងថ្មីភ្លាមៗ។
- **🔑 គាំទ្រ Multi-Account Gemini API Keys៖** ដាក់ API Key ច្រើនព្រមគ្នា មានប៊ូតុងពិនិត្យសុខភាព Key និងប្តូរ Key ស្វ័យប្រវត្តិ។
- **💬 ជីមីណាយឆាត (Gemini Chat)៖** ជួយសម្រួលស្គ្រីបរឿង និងសរសេរ Caption ផុស TikTok / Facebook Reels / YouTube។

---

## 📁 រចនាសម្ព័ន្ធឯកសារក្នុងកញ្ចប់
```text
khmer-drama-ai-dubber/
├── app.py                            # កម្មវិធី Streamlit (UI ងងឹតបែបភាពយន្តសម្រាប់ទូរស័ព្ទ)
├── dubbing_engine.py                 # ប្រព័ន្ធបកប្រែ Gemini, TTS & FFmpeg Mixing
├── requirements.txt                  # Python Libraries
├── packages.txt                      # ដំឡើង ffmpeg ស្វ័យប្រវត្តិលើ Streamlit Cloud (សំខាន់ណាស់!)
├── .gitignore                        # ការពារ API Key
├── README.md                         # ការណែនាំ
└── .streamlit/
    ├── config.toml                   # Dark Neon Theme + Max Upload 200MB
    └── secrets.toml.example          # គំរូដាក់ API Key
```

---

## 🚀 របៀបដាក់ឱ្យរត់លើ GitHub & Streamlit Cloud (ឥតគិតថ្លៃ)

1. **យក Gemini API Key៖** ចូល [Google AI Studio](https://aistudio.google.com/apikey) → ចុច **Create API key**។
2. **Upload ទៅ GitHub៖**
   - ពន្លា (Unzip) កញ្ចប់នេះ។
   - បង្កើត Repository ថ្មីលើ GitHub (ឧ. `khmer-drama-ai-dubber`) ហើយ Upload ឯកសារទាំងអស់ចូល (កុំភ្លេច **`packages.txt`** ដើម្បីឱ្យមាន `ffmpeg`!)។
3. **Deploy លើ Streamlit Cloud៖**
   - ចូល [share.streamlit.io](https://share.streamlit.io) → **Create app** → ជ្រើស Repository និង `app.py`។
   - ចុច **Advanced settings** → ដាក់ក្នុង **Secrets**៖
     ```toml
     GEMINI_API_KEY = "AIzaSy_API_KEY_របស់អ្នក"
     ```
   - ចុច **Deploy!** រង់ចាំប្រហែល ២ នាទី (លើកដំបូង Streamlit នឹងដំឡើង `ffmpeg` ពី `packages.txt`)។
4. **ដាក់លើអេក្រង់ទូរស័ព្ទ៖**
   - **iPhone (Safari):** Share → **Add to Home Screen**
   - **Android (Chrome):** ⋮ → **Add to Home screen**
