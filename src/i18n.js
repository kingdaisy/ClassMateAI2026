/**
 * UI locale: Chinese / English. Stored in localStorage as ui_locale (zh | en).
 */

export const UI_LOCALE_KEY = 'ui_locale'

export function getUiLocale() {
  const v = (localStorage.getItem(UI_LOCALE_KEY) || 'zh').trim()
  return v === 'en' ? 'en' : 'zh'
}

export function setUiLocale(loc) {
  localStorage.setItem(UI_LOCALE_KEY, loc === 'en' ? 'en' : 'zh')
}

/** @type {Record<string, Record<string, string>>} */
const MESSAGES = {
  zh: {
    'app.title': 'ClassMateAI - 留学生智能听课助手',
    'app.tagline': '留学生智能听课助手',
    'header.layoutToggle': '切换排版：上下 / 左右',
    'header.sidebar': '展开/隐藏侧边栏',
    'header.settings': 'API 设置',
    'settings.title': 'API 设置',
    'settings.uiLocale': '界面语言',
    'settings.uiLocale.zh': '中文',
    'settings.uiLocale.en': 'English',
    'settings.provider': 'AI 服务商',
    'settings.apiUrl': 'API 地址',
    'settings.apiKey': 'API Key',
    'settings.model': '模型',
    'settings.targetLang': '翻译目标语言',
    'settings.speechLang': '录音识别语言（Whisper）',
    'settings.speechLangHint':
      '与「翻译目标语言」无关。转写在浏览器本地用 Whisper 完成，音频不会上传。请按课堂主要用语选择。',
    'settings.keyHint':
      '你的 Key 仅保存在本地浏览器，不会上传到任何服务器；切换「AI 服务商」时会自动显示该服务商已保存的 Key。若出现 401，请确认未混用其它平台的密钥。',
    'settings.save': '保存设置',
    'settings.placeholder.url': 'https://api.example.com/v1/chat/completions',
    'settings.placeholder.key': '输入你的 API Key',
    'settings.placeholder.model': 'gemini-2.5-flash',
    'outline.railAria': '文档大纲',
    'outline.expandTab': '展开文档大纲',
    'outline.resizerRail': '左右拖动调整文档大纲宽度',
    'outline.summary': '文档大纲',
    'outline.hintStack': '点击标题收起侧栏 · 条目跳转',
    'outline.hintPanel': '点击展开/收起 · 条目跳转页面',
    'outline.hintTranslated': '译文 · 点击展开/收起 · 条目跳转页面',
    'outline.resizerH': '上下拖动调整大纲区域高度',
    'panel.originalLong': '原版 PPT / PDF',
    'panel.originalShort': '原版',
    'panel.translatedLong': '翻译版本',
    'panel.translatedShort': '翻译',
    'panel.targetLangTitle': '文档翻译目标语言，与「设置」中同步',
    'upload.hint': '拖拽 PPTX / PDF 文件到这里，或点击上传',
    'upload.choose': '选择文件',
    'translated.placeholder': '上传文件后自动翻译',
    'download.toggle': '下载 PDF \u25be',
    'download.translatedOnly': '仅翻译版',
    'download.bilingual': '原文+翻译 对照版',
    'btn.aiTranslate': 'AI 精翻',
    'btn.aiTranslate.title': '使用 AI 进行更精准的学术翻译（需配置 API Key）',
    'tab.chat': 'AI 助手',
    'tab.recorder': '录音转写',
    'chat.welcomeHtml': `<p>你好！我是 ClassMateAI 助手。上传 PPT/PDF 后，我可以帮你：</p>
<ul>
<li>解释课件上的知识点</li>
<li>翻译专业术语</li>
<li>回答你的任何问题</li>
</ul>
<p><strong>免费使用 AI 功能只需 3 步（默认推荐 Gemini，在美使用方便）：</strong></p>
<p>1. 打开 <a href="https://aistudio.google.com/apikey" target="_blank" style="color:var(--accent)">Google AI Studio</a>，用 Google 账号登录</p>
<p>2. 创建 API key 并复制</p>
<p>3. 点击右上角 \u2699\ufe0f，选择「Google Gemini」，粘贴密钥并保存</p>`,
    'chat.suggestExplain': '\u2728 讲解这一页',
    'chat.suggestSummarize': '\ud83d\udcdd 总结文档',
    'chat.newbieLabel': '小白模式',
    'chat.newbieTitle': '勾选后，AI将用最通俗易懂的语言，假设您是零基础进行详细讲解',
    'chat.inputPlaceholder': '输入问题，按 Enter 发送...',
    'chat.send': '发送',
    'recorder.start': '开始录音',
    'recorder.stop': '停止录音',
    'recorder.langLabel': '识别语言',
    'recorder.langTitle':
      'Whisper 转写语言，与右上角「设置」\u203a「录音识别语言」同步。请按课堂主要用语选择。',
    'recorder.langAria': '录音识别语言',
    'recorder.hint': '本地 Whisper 分段转写，音频不上传 · 与设置中的识别语言同步',
    'recorder.transcriptTitle': '转写文本',
    'recorder.loadingModel': '正在加载 Whisper 模型（首次会下载并缓存）…',
    'recorder.modelProgress': '正在下载 Whisper 模型… {pct}%',
    'recorder.transcribing': '正在用 Whisper 转写…',
    'recorder.finalizing': '正在完成最后一段转写…',
    'recorder.correct': '\ud83d\udd0d AI 勘误',
    'recorder.correct.title': 'AI 勘误校正',
    'recorder.saveTxt': '\ud83d\udcbe 保存文本',
    'recorder.saveTxt.title': '保存文本',
    'recorder.saveAudio': '\ud83c\udfb5 保存录音',
    'recorder.saveAudio.title': '保存录音',
    'recorder.placeholder': '录音开始后，Whisper 转写文本将显示在这里...',
    'recorder.listening': '正在聆听，稍后显示转写…',
    'typing.label': '正在生成回复',
    'toast.settingsSaved': '设置已保存',
    'toast.targetLangChanged': '已切换翻译目标语言，正在按新语言重新翻译…',
    'toast.badFileType': '请上传 .pptx 或 .pdf 格式的文件',
    'toast.parsing': '正在解析 {type}...',
    'toast.emptyFile': '文件中没有找到内容',
    'toast.parsed': '成功解析 {n} 页，正在自动翻译...',
    'toast.parseFail': '文件解析失败: {msg}',
    'toast.needKeyForTranslate': '配置 API Key 后可使用 AI 精翻（更准确的学术翻译）',
    'toast.translateDone': 'AI 精翻完成（术语更准确）',
    'toast.translateFail': 'AI 精翻失败: {msg}',
    'toast.pdfNoFile': '没有可下载的 PDF 文件',
    'toast.pdfDownloaded': '{suffix} PDF 已下载',
    'toast.pdfFail': 'PDF 下载失败: {msg}',
    'toast.configureKey':
      '\u8bf7\u5148\u5728 \u2699\ufe0f \u8bbe\u7f6e\u4e2d\u914d\u7f6e API Key\uff08\u63a8\u8350 Google AI Studio / Gemini \u514d\u8d39\u989d\u5ea6\uff09',
    'toast.configureKeyHint':
      '\u70b9\u51fb\u53f3\u4e0a\u89d2 \u2699\ufe0f \u914d\u7f6e Gemini\uff08Google AI Studio\uff09\u7b49\u514d\u8d39 API Key\uff0c\u5373\u53ef\u4f7f\u7528 AI \u529f\u80fd',
    'toast.recordStopped': '录音已停止',
    'toast.recordStart': '开始录音。Whisper 会每隔几秒更新转写…',
    'toast.correctDone': '勘误校正完成',
    'toast.correctFail': '校正失败: {msg}',
    'toast.txtSaved': '文本已保存',
    'toast.audioSaved': '录音已保存',
    'toast.chatError': '出错了: {msg}',
    'translate.loading': '正在翻译...',
    'translate.fail': '翻译失败: {msg}',
    'aiRefine.loading': 'AI 正在精翻（术语更准确）...',
    'aiRefine.btnLoading': 'AI 精翻中...',
    'aiRefine.fail': 'AI 精翻失败: {msg}',
    'pdf.remaining': '翻译剩余 {n} 页...',
    'pdf.generating': '生成 PDF...',
    'pdf.suffixTranslated': '翻译版',
    'pdf.suffixBilingual': '对照版',
    'slide.notes': '备注：',
    'slide.translatedBadge': '(翻译)',
    'slide.pageAlt': '第 {n} 页',
    'slide.pageAltTrans': '第 {n} 页（翻译）',
    'context.fullDoc': '--- 整份文档参考内容 ---',
    'context.pageLine': '[第 {n} 页]',
    'context.slideCtx': '[第{n}页]',
    'chat.msg.explainSlide': '请讲解这一页PPT的主要内容',
    'chat.msg.summarize': '请简要总结这份文档',
    'chat.newbie.suffix':
      '\n\n(\u63d0\u793a\uff1a\u5047\u8bbe\u6211\u662f\u4e00\u540d\u6ca1\u6709\u592a\u591a\u57fa\u7840\u7684\u5c0f\u767d\uff0c\u8bf7\u7528\u6700\u901a\u4fd7\u6613\u61c2\u7684\u65b9\u5f0f\u7ed9\u6211\u8bb2\u89e3\u3002)',
    'chat.newbie.prefix': '(\u5c0f\u767d\u6a21\u5f0f) ',
    'correct.loading': '校正中...',
    'error.micPermission': '\u65e0\u6cd5\u83b7\u53d6\u9ea6\u514b\u98ce\u6743\u9650\uff0c\u8bf7\u5141\u8bb8\u6d4f\u89c8\u5668\u8bbf\u95ee\u9ea6\u514b\u98ce',
    'error.whisperLoad':
      'Whisper 模型加载失败。请检查网络后重试（首次需要从 Hugging Face 下载模型，之后会缓存在本机）。',
    'error.apiKeyIllegal':
      'API Key \u542b\u6709\u975e\u6cd5\u5b57\u7b26\uff08\u5e38\u89c1\u4e8e\u590d\u5236\u65f6\u6df7\u5165\u4e2d\u6587\u3001\u5168\u89d2\u6807\u70b9\u6216\u4e0d\u53ef\u89c1\u5b57\u7b26\uff09\uff0c\u6d4f\u89c8\u5668\u65e0\u6cd5\u5c06\u5176\u5199\u5165\u8bf7\u6c42\u5934\u3002\u8bf7\u6e05\u7a7a\u5bc6\u94a5\u6846\uff0c\u53ea\u7c98\u8d34\u5b98\u7f51\u5bc6\u94a5\uff08\u4e00\u822c\u4e3a\u82f1\u6587\u3001\u6570\u5b57\u3001\u6a2a\u7ebf\u7b49\uff09\uff0c\u4fdd\u5b58\u540e\u518d\u8bd5\u3002',
    'error.needApiKey':
      '\u8bf7\u5148\u70b9\u51fb\u53f3\u4e0a\u89d2 \u2699\ufe0f \u914d\u7f6e API Key\uff08\u9ed8\u8ba4\u63a8\u8350 Google AI Studio \u514d\u8d39\u83b7\u53d6 Gemini\uff09',
    'error.freeTranslateFail':
      '\u514d\u8d39\u7ffb\u8bd1\u6682\u65f6\u4e0d\u53ef\u7528\uff08{status}\uff09\u3002\u8fd9\u4e0d\u662f\u7f51\u7ad9\u5171\u7528\u914d\u989d\uff1a\u8bf7\u6c42\u7531\u4f60\u7684\u6d4f\u89c8\u5668\u76f4\u63a5\u53d1\u7ed9 Google\u3002\u8bf7\u7a0d\u540e\u518d\u8bd5\uff0c\u6216\u786e\u8ba4\u5f53\u524d\u7f51\u7edc\u80fd\u8bbf\u95ee Google\u3002',
    'error.apiWrapper': 'API \u9519\u8bef ({status}): {body}{hint}',
    'apiHint.401.siliconflow':
      '\uff08401\uff1a\u7845\u57fa\u6d41\u52a8\u6821\u9a8c\u5bc6\u94a5\u5931\u8d25\u3002\u8bf7\u4f7f\u7528 cloud.siliconflow.cn \u521b\u5efa\u7684 API \u5bc6\u94a5\uff0c\u52ff\u6df7\u7528 Gemini/DeepSeek \u7b49\u5176\u5b83\u5e73\u53f0 Key\uff1b\u5bc6\u94a5\u6846\u53ea\u586b Key \u672c\u8eab\uff0c\u4e0d\u8981\u542b\u300cBearer \u300d\u524d\u7f00\uff1b\u5207\u6362\u670d\u52a1\u5546\u540e\u8bf7\u70b9\u4fdd\u5b58\u3002\uff09',
    'apiHint.401.gemini': '\uff08401\uff1aGemini API Key \u65e0\u6548\uff0c\u8bf7\u4ece Google AI Studio \u521b\u5efa\u5e76\u4fdd\u5b58\u3002\uff09',
    'apiHint.401.generic':
      '\uff08401\uff1aAPI Key \u65e0\u6548\u6216\u4e0e\u670d\u52a1\u5546\u4e0d\u5339\u914d\uff0c\u8bf7\u5728\u8bbe\u7f6e\u4e2d\u6838\u5bf9\u540e\u4fdd\u5b58\u3002\uff09',
    'apiHint.429.limit0':
      '\uff08429\uff1a\u5f53\u524d\u8d26\u53f7\u4e0b\u8be5\u6a21\u578b\u514d\u8d39\u989d\u5ea6\u53ef\u80fd\u4e3a 0 \u6216\u5df2\u7528\u5c3d\u3002\u8bf7\u5230 Google AI Studio \u67e5\u770b\u914d\u989d/\u7ed3\u7b97\uff0c\u6216\u7a0d\u540e\u518d\u8bd5\uff1b\u4e5f\u53ef\u5728\u8bbe\u7f6e\u4e2d\u66f4\u6362\u5176\u5b83 Gemini \u6a21\u578b\u6216\u6539\u7528 SiliconFlow\u3001DeepSeek \u7b49\u670d\u52a1\u5546\u3002\uff09',
    'apiHint.429.retry': '\uff08429\uff1a\u8bf7\u6c42\u8fc7\u9891\uff0c\u7ea6 {sec} \u79d2\u540e\u53ef\u518d\u8bd5\uff1b\u6216\u6362\u6a21\u578b/\u670d\u52a1\u5546\u3002\uff09',
    'apiHint.429.generic':
      '\uff08429\uff1a\u8d85\u51fa\u914d\u989d\u6216\u9891\u7387\u9650\u5236\uff0c\u8bf7\u7a0d\u540e\u91cd\u8bd5\uff0c\u6216\u5728\u8bbe\u7f6e\u4e2d\u66f4\u6362\u6a21\u578b/\u670d\u52a1\u5546\u3002\uff09',
    'apiHint.503.flash20':
      '\uff08503\uff1a\u670d\u52a1\u7e41\u5fd9\uff0c\u5df2\u81ea\u52a8\u91cd\u8bd5\u4ecd\u5931\u8d25\u3002\u8bf7\u7a0d\u540e\u518d\u8bd5\uff0c\u6216\u5728\u8bbe\u7f6e\u4e2d\u6539\u7528\u5176\u5b83\u670d\u52a1\u5546\u3002\uff09',
    'apiHint.503.gemini':
      '\uff08503\uff1a\u670d\u52a1\u7e41\u5fd9\uff0c\u5df2\u81ea\u52a8\u91cd\u8bd5\u4ecd\u5931\u8d25\u3002\u53ef\u7a0d\u540e\u518d\u8bd5\uff0c\u6216\u5728\u8bbe\u7f6e\u4e2d\u5c06\u6a21\u578b\u6539\u4e3a gemini-2.0-flash / \u5176\u5b83\u53ef\u7528\u6a21\u578b\u3002\uff09',
    'option.target.zh': '中文',
    'option.target.en': '英文',
    'option.target.ja': '日本語',
    'option.target.ko': '한국어',
    'option.target.es': 'Español',
    'option.target.fr': 'Français',
    'option.speech.en': 'English',
    'option.speech.zh': '中文',
    'option.speech.ja': '日本語',
    'option.speech.ko': '한국어',
    'option.speech.es': 'Español',
    'option.speech.fr': 'Français',
    'option.provider.gemini': 'Google Gemini（推荐 · 在美易用 · 免费额度）',
    'option.provider.siliconflow': '硅基流动 SiliconFlow（国内备选，有永久免费模型）',
    'option.provider.deepseek': 'DeepSeek（注册送免费额度）',
    'option.provider.openai': 'OpenAI',
    'option.provider.custom': '自定义（兼容 OpenAI 格式）',
  },
  en: {
    'app.title': 'ClassMateAI - Smart lecture assistant',
    'app.tagline': 'Smart lecture assistant for international students',
    'header.layoutToggle': 'Toggle layout: stacked / side by side',
    'header.sidebar': 'Show or hide side panel',
    'header.settings': 'API settings',
    'settings.title': 'API settings',
    'settings.uiLocale': 'Interface language',
    'settings.uiLocale.zh': '中文',
    'settings.uiLocale.en': 'English',
    'settings.provider': 'AI provider',
    'settings.apiUrl': 'API URL',
    'settings.apiKey': 'API Key',
    'settings.model': 'Model',
    'settings.targetLang': 'Translation target language',
    'settings.speechLang': 'Speech recognition language (Whisper)',
    'settings.speechLangHint':
      'Independent of translation language. Whisper runs locally in the browser; audio is not uploaded. Pick the main lecture language.',
    'settings.keyHint':
      'Your key stays in this browser only. When you switch provider, the saved key for that provider is shown. If you see 401, make sure keys are not mixed across providers.',
    'settings.save': 'Save settings',
    'settings.placeholder.url': 'https://api.example.com/v1/chat/completions',
    'settings.placeholder.key': 'Paste your API key',
    'settings.placeholder.model': 'gemini-2.5-flash',
    'outline.railAria': 'Document outline',
    'outline.expandTab': 'Expand outline',
    'outline.resizerRail': 'Drag to resize outline width',
    'outline.summary': 'Outline',
    'outline.hintStack': 'Click title to collapse · Jump to slide',
    'outline.hintPanel': 'Expand/collapse · Jump to slide',
    'outline.hintTranslated': 'Translated · Expand/collapse · Jump to slide',
    'outline.resizerH': 'Drag to resize outline height',
    'panel.originalLong': 'Original PPT / PDF',
    'panel.originalShort': 'Original',
    'panel.translatedLong': 'Translated',
    'panel.translatedShort': 'Translated',
    'panel.targetLangTitle': 'Document translation target (synced with Settings)',
    'upload.hint': 'Drop a PPTX / PDF here, or click to upload',
    'upload.choose': 'Choose file',
    'translated.placeholder': 'Upload a file to translate automatically',
    'download.toggle': 'Download PDF \u25be',
    'download.translatedOnly': 'Translated only',
    'download.bilingual': 'Bilingual (original + translation)',
    'btn.aiTranslate': 'AI refine',
    'btn.aiTranslate.title': 'More accurate academic translation (requires API key)',
    'tab.chat': 'AI assistant',
    'tab.recorder': 'Recording',
    'chat.welcomeHtml': `<p>Hi! I'm ClassMateAI. After you upload a PPT/PDF, I can:</p>
<ul>
<li>Explain concepts from your slides</li>
<li>Translate technical terms</li>
<li>Answer your questions</li>
</ul>
<p><strong>Three steps to use AI for free (Gemini recommended):</strong></p>
<p>1. Open <a href="https://aistudio.google.com/apikey" target="_blank" style="color:var(--accent)">Google AI Studio</a> and sign in</p>
<p>2. Create an API key and copy it</p>
<p>3. Click \u2699\ufe0f, choose Google Gemini, paste the key, and save</p>`,
    'chat.suggestExplain': '\u2728 Explain this slide',
    'chat.suggestSummarize': '\ud83d\udcdd Summarize document',
    'chat.newbieLabel': 'Beginner mode',
    'chat.newbieTitle': 'When checked, answers use very simple language for beginners',
    'chat.inputPlaceholder': 'Type a message. Press Enter to send\u2026',
    'chat.send': 'Send',
    'recorder.start': 'Start recording',
    'recorder.stop': 'Stop recording',
    'recorder.langLabel': 'Language',
    'recorder.langTitle':
      'Whisper language for transcription (same as Settings \u203a Speech recognition). Pick the main lecture language.',
    'recorder.langAria': 'Speech recognition language',
    'recorder.hint': 'Local Whisper, audio stays on this device \u00b7 Synced with Settings',
    'recorder.transcriptTitle': 'Transcript',
    'recorder.loadingModel': 'Loading Whisper (first run downloads and caches the model)\u2026',
    'recorder.modelProgress': 'Downloading Whisper\u2026 {pct}%',
    'recorder.transcribing': 'Transcribing with Whisper\u2026',
    'recorder.finalizing': 'Finishing the last transcript segment\u2026',
    'recorder.correct': '\ud83d\udd0d AI clean-up',
    'recorder.correct.title': 'AI transcript cleanup',
    'recorder.saveTxt': '\ud83d\udcbe Save text',
    'recorder.saveTxt.title': 'Save text',
    'recorder.saveAudio': '\ud83c\udfb5 Save audio',
    'recorder.saveAudio.title': 'Save recording',
    'recorder.placeholder': 'Whisper transcript appears here after you start recording\u2026',
    'recorder.listening': 'Listening\u2026 transcript will appear shortly',
    'typing.label': 'Generating reply',
    'toast.settingsSaved': 'Settings saved',
    'toast.targetLangChanged': 'Target language updated. Retranslating…',
    'toast.badFileType': 'Please upload a .pptx or .pdf file',
    'toast.parsing': 'Parsing {type}\u2026',
    'toast.emptyFile': 'No content found in file',
    'toast.parsed': 'Loaded {n} page(s). Translating\u2026',
    'toast.parseFail': 'Could not parse file: {msg}',
    'toast.needKeyForTranslate': 'Configure an API key to use AI refine translation',
    'toast.translateDone': 'AI refine translation finished',
    'toast.translateFail': 'AI refine failed: {msg}',
    'toast.pdfNoFile': 'No PDF file to download',
    'toast.pdfDownloaded': '{suffix} PDF downloaded',
    'toast.pdfFail': 'PDF download failed: {msg}',
    'toast.configureKey':
      'Configure an API key in \u2699\ufe0f Settings (Gemini via Google AI Studio is recommended)',
    'toast.configureKeyHint':
      'Click \u2699\ufe0f and add a free API key (e.g. Gemini via Google AI Studio) to enable AI features',
    'toast.recordStopped': 'Recording stopped',
    'toast.recordStart': 'Recording. Whisper updates the transcript every few seconds\u2026',
    'toast.correctDone': 'Cleanup finished',
    'toast.correctFail': 'Cleanup failed: {msg}',
    'toast.txtSaved': 'Text saved',
    'toast.audioSaved': 'Recording saved',
    'toast.chatError': 'Error: {msg}',
    'translate.loading': 'Translating\u2026',
    'translate.fail': 'Translation failed: {msg}',
    'aiRefine.loading': 'AI refining translation\u2026',
    'aiRefine.btnLoading': 'Refining\u2026',
    'aiRefine.fail': 'AI refine failed: {msg}',
    'pdf.remaining': 'Translating {n} remaining page(s)\u2026',
    'pdf.generating': 'Building PDF\u2026',
    'pdf.suffixTranslated': 'translated',
    'pdf.suffixBilingual': 'bilingual',
    'slide.notes': 'Notes:',
    'slide.translatedBadge': '(translated)',
    'slide.pageAlt': 'Page {n}',
    'slide.pageAltTrans': 'Page {n} (translated)',
    'context.fullDoc': '--- Full document reference ---',
    'context.pageLine': '[Page {n}]',
    'context.slideCtx': '[Slide {n}]',
    'chat.msg.explainSlide': 'Explain the main points of this slide.',
    'chat.msg.summarize': 'Give a concise summary of this document.',
    'chat.newbie.suffix':
      '\n\n(Assume I am a beginner; explain in the simplest, most approachable way.)',
    'chat.newbie.prefix': '(Beginner mode) ',
    'correct.loading': 'Cleaning up\u2026',
    'error.micPermission': 'Could not access the microphone. Please allow microphone access in your browser.',
    'error.whisperLoad':
      'Could not load Whisper. Check your network and try again (the model downloads from Hugging Face once, then stays cached).',
    'error.apiKeyIllegal':
      'The API key contains invalid characters (often from copying hidden or non-ASCII characters). Clear the field and paste only the key from the provider.',
    'error.needApiKey':
      'Open \u2699\ufe0f Settings and add an API key (Google AI Studio / Gemini free tier is recommended).',
    'error.freeTranslateFail':
      'Free translation is temporarily unavailable ({status}). This is not a shared site quota: your browser calls Google directly. Try again shortly, or check that this network can reach Google.',
    'error.apiWrapper': 'API error ({status}): {body}{hint}',
    'apiHint.401.siliconflow':
      '(401: SiliconFlow rejected the key. Use a key from cloud.siliconflow.cn; do not mix keys across providers; paste the raw key without a Bearer prefix; save after switching provider.)',
    'apiHint.401.gemini': '(401: Invalid Gemini API key. Create one in Google AI Studio and save it.)',
    'apiHint.401.generic': '(401: API key invalid or wrong provider. Check Settings and save.)',
    'apiHint.429.limit0':
      '(429: This model may have no free quota left. Check Google AI Studio billing/quota, wait, or switch model/provider.)',
    'apiHint.429.retry': '(429: Rate limited. Retry in about {sec}s, or change model/provider.)',
    'apiHint.429.generic': '(429: Quota or rate limit exceeded. Retry later or change model/provider.)',
    'apiHint.503.flash20':
      '(503: Service busy after retries. Try again later or switch provider.)',
    'apiHint.503.gemini':
      '(503: Service busy after retries. Try gemini-2.0-flash or another model, or wait.)',
    'option.target.zh': '中文',
    'option.target.en': 'English',
    'option.target.ja': '日本語',
    'option.target.ko': '한국어',
    'option.target.es': 'Español',
    'option.target.fr': 'Français',
    'option.speech.en': 'English',
    'option.speech.zh': 'Chinese',
    'option.speech.ja': '日本語',
    'option.speech.ko': '한국어',
    'option.speech.es': 'Español',
    'option.speech.fr': 'Français',
    'option.provider.gemini': 'Google Gemini (recommended \u00b7 free tier)',
    'option.provider.siliconflow': 'SiliconFlow (China-friendly \u00b7 free models)',
    'option.provider.deepseek': 'DeepSeek (signup credits)',
    'option.provider.openai': 'OpenAI',
    'option.provider.custom': 'Custom (OpenAI-compatible)',
  },
}

export function t(key, params = {}) {
  const locale = getUiLocale()
  let s = MESSAGES[locale]?.[key] ?? MESSAGES.zh[key] ?? key
  if (typeof s === 'string' && params && typeof params === 'object') {
    for (const k of Object.keys(params)) {
      s = s.split(`{${k}}`).join(String(params[k]))
    }
  }
  return s
}

const PROVIDER_GUIDE_KEYS = {
  gemini: 'guide.gemini',
  siliconflow: 'guide.siliconflow',
  deepseek: 'guide.deepseek',
  openai: 'guide.openai',
  custom: 'guide.custom',
}

const MODEL_HINT_KEYS = {
  gemini: 'hint.model.gemini',
  siliconflow: 'hint.model.siliconflow',
  deepseek: 'hint.model.deepseek',
  openai: 'hint.model.openai',
  custom: 'hint.model.custom',
}

function extendGuideMessages() {
  const guidesZh = {
    'guide.gemini':
      '\u5728\u7f8e\u7559\u5b66\u751f\u63a8\u8350\uff1a\u8bbf\u95ee <a href="https://aistudio.google.com/apikey" target="_blank" style="color:var(--accent);text-decoration:underline">Google AI Studio</a> \u4f7f\u7528 Google \u8d26\u53f7\u767b\u5f55 \u2192 \u521b\u5efa API key \u2192 \u7c98\u8d34\u5230\u4e0b\u65b9\u3002Gemini \u63d0\u4f9b\u514d\u8d39\u989d\u5ea6\uff08\u4ee5\u5b98\u7f51\u8bf4\u660e\u4e3a\u51c6\uff09\u3002',
    'guide.siliconflow':
      '\u514d\u8d39\u83b7\u53d6 API Key\uff1a\u8bbf\u95ee <a href="https://cloud.siliconflow.cn" target="_blank" style="color:var(--accent);text-decoration:underline">cloud.siliconflow.cn</a> \u6ce8\u518c \u2192 \u8fdb\u5165\u300cAPI \u5bc6\u94a5\u300d\u9875\u9762 \u2192 \u521b\u5efa\u5bc6\u94a5 \u2192 \u7c98\u8d34\u5230\u4e0b\u65b9\u3002\u6ce8\u518c\u5373\u9001\u514d\u8d39\u989d\u5ea6\uff0cQwen3-8B \u7b49\u6a21\u578b\u6c38\u4e45\u514d\u8d39\uff01',
    'guide.deepseek':
      '\u8bbf\u95ee <a href="https://platform.deepseek.com" target="_blank" style="color:var(--accent);text-decoration:underline">platform.deepseek.com</a> \u6ce8\u518c \u2192 \u300cAPI Keys\u300d\u9875\u9762\u521b\u5efa\u5bc6\u94a5\u3002\u65b0\u7528\u6237\u6ce8\u518c\u9001\u514d\u8d39\u989d\u5ea6\u3002',
    'guide.openai':
      '\u8bbf\u95ee <a href="https://platform.openai.com" target="_blank" style="color:var(--accent);text-decoration:underline">platform.openai.com</a> \u6ce8\u518c\u5e76\u521b\u5efa API Key\uff08\u9700\u4ed8\u8d39\uff09\u3002',
    'guide.custom': '\u8f93\u5165\u4efb\u4f55\u517c\u5bb9 OpenAI \u683c\u5f0f\u7684 API \u5730\u5740\u548c\u5bc6\u94a5\u3002',
    'hint.model.gemini':
      '\u63a8\u8350\u6a21\u578b\uff1agemini-2.5-flash\u3001gemini-2.0-flash\uff08\u4ee5 AI Studio \u4e2d\u53ef\u7528\u6a21\u578b\u540d\u4e3a\u51c6\uff09',
    'hint.model.siliconflow':
      '\u514d\u8d39\u6a21\u578b\uff1aQwen/Qwen3-8B\u3001THUDM/glm-4-9b-chat\u3001internlm/internlm2_5-7b-chat',
    'hint.model.deepseek': '\u63a8\u8350\u6a21\u578b\uff1adeepseek-chat\u3001deepseek-reasoner',
    'hint.model.openai': '\u63a8\u8350\u6a21\u578b\uff1agpt-4o-mini\u3001gpt-4o\u3001gpt-3.5-turbo',
    'hint.model.custom': '\u8f93\u5165\u5bf9\u5e94\u670d\u52a1\u5546\u7684\u6a21\u578b\u540d\u79f0',
  }
  const guidesEn = {
    'guide.gemini':
      'Recommended: open <a href="https://aistudio.google.com/apikey" target="_blank" style="color:var(--accent);text-decoration:underline">Google AI Studio</a>, sign in \u2192 create an API key \u2192 paste below. Free tier subject to Google\u2019s terms.',
    'guide.siliconflow':
      'Get a key at <a href="https://cloud.siliconflow.cn" target="_blank" style="color:var(--accent);text-decoration:underline">cloud.siliconflow.cn</a> \u2192 API keys \u2192 create \u2192 paste below. Free credits; some models stay free.',
    'guide.deepseek':
      'Sign up at <a href="https://platform.deepseek.com" target="_blank" style="color:var(--accent);text-decoration:underline">platform.deepseek.com</a> \u2192 API Keys \u2192 create a key.',
    'guide.openai':
      'Sign up at <a href="https://platform.openai.com" target="_blank" style="color:var(--accent);text-decoration:underline">platform.openai.com</a> and create a paid API key.',
    'guide.custom': 'Enter any OpenAI-compatible endpoint and API key.',
    'hint.model.gemini': 'Try gemini-2.5-flash or gemini-2.0-flash (see AI Studio for exact names)',
    'hint.model.siliconflow':
      'Free-tier examples: Qwen/Qwen3-8B, THUDM/glm-4-9b-chat, internlm/internlm2_5-7b-chat',
    'hint.model.deepseek': 'Examples: deepseek-chat, deepseek-reasoner',
    'hint.model.openai': 'Examples: gpt-4o-mini, gpt-4o, gpt-3.5-turbo',
    'hint.model.custom': 'Use the model name required by your provider',
  }
  Object.assign(MESSAGES.zh, guidesZh)
  Object.assign(MESSAGES.en, guidesEn)
}

extendGuideMessages()

export function getProviderGuideHtml(provider) {
  const k = PROVIDER_GUIDE_KEYS[provider]
  return k ? t(k) : ''
}

export function getModelHintText(provider) {
  const k = MODEL_HINT_KEYS[provider]
  return k ? t(k) : ''
}

function setTextIfPresent(sel, key) {
  const el = document.querySelector(sel)
  if (el) el.textContent = t(key)
}

function setAttrIfPresent(sel, attr, key) {
  const el = document.querySelector(sel)
  if (el) el.setAttribute(attr, t(key))
}

function refreshSelectOptionTexts(selectId, valueToKey) {
  const sel = document.getElementById(selectId)
  if (!sel) return
  for (const opt of sel.querySelectorAll('option')) {
    const k = valueToKey[opt.value]
    if (k) opt.textContent = t(k)
  }
}

export function applyStaticI18n() {
  const locale = getUiLocale()
  document.documentElement.lang = locale === 'en' ? 'en' : 'zh-CN'
  document.title = t('app.title')

  setTextIfPresent('.tagline', 'app.tagline')
  setAttrIfPresent('#btn-toggle-layout', 'title', 'header.layoutToggle')
  setAttrIfPresent('#btn-toggle-assistant', 'title', 'header.sidebar')
  setAttrIfPresent('#btn-settings', 'title', 'header.settings')

  setTextIfPresent('#settings-modal .modal-header h2', 'settings.title')
  setTextIfPresent('label[for="ui-locale"]', 'settings.uiLocale')
  setTextIfPresent('label[for="api-provider"]', 'settings.provider')
  setTextIfPresent('label[for="api-url"]', 'settings.apiUrl')
  setTextIfPresent('label[for="api-key"]', 'settings.apiKey')
  setTextIfPresent('label[for="api-model"]', 'settings.model')
  setTextIfPresent('label[for="target-lang"]', 'settings.targetLang')
  setAttrIfPresent('#panel-target-lang', 'title', 'panel.targetLangTitle')
  setAttrIfPresent('#panel-target-lang', 'aria-label', 'panel.targetLangTitle')
  setTextIfPresent('label[for="speech-recognition-lang"]', 'settings.speechLang')
  const keyHint = document.querySelector('#api-key')?.nextElementSibling
  if (keyHint?.tagName === 'SMALL') keyHint.textContent = t('settings.keyHint')
  const speechSmall = document.querySelector('#speech-recognition-lang')?.nextElementSibling
  if (speechSmall?.tagName === 'SMALL') speechSmall.textContent = t('settings.speechLangHint')
  setTextIfPresent('#btn-save-settings', 'settings.save')

  document.querySelector('#api-url')?.setAttribute('placeholder', t('settings.placeholder.url'))
  document.querySelector('#api-key')?.setAttribute('placeholder', t('settings.placeholder.key'))
  document.querySelector('#api-model')?.setAttribute('placeholder', t('settings.placeholder.model'))

  const uiLocaleSel = document.getElementById('ui-locale')
  if (uiLocaleSel) {
    uiLocaleSel.value = locale
    const oZh = uiLocaleSel.querySelector('option[value="zh"]')
    const oEn = uiLocaleSel.querySelector('option[value="en"]')
    if (oZh) oZh.textContent = t('settings.uiLocale.zh')
    if (oEn) oEn.textContent = t('settings.uiLocale.en')
  }

  refreshSelectOptionTexts('api-provider', {
    gemini: 'option.provider.gemini',
    siliconflow: 'option.provider.siliconflow',
    deepseek: 'option.provider.deepseek',
    openai: 'option.provider.openai',
    custom: 'option.provider.custom',
  })
  const targetLangOptionKeys = {
    中文: 'option.target.zh',
    英文: 'option.target.en',
    日本語: 'option.target.ja',
    한국어: 'option.target.ko',
    Español: 'option.target.es',
    Français: 'option.target.fr',
  }
  refreshSelectOptionTexts('target-lang', targetLangOptionKeys)
  refreshSelectOptionTexts('panel-target-lang', targetLangOptionKeys)
  refreshSelectOptionTexts('speech-recognition-lang', {
    'en-US': 'option.speech.en',
    'zh-CN': 'option.speech.zh',
    'ja-JP': 'option.speech.ja',
    'ko-KR': 'option.speech.ko',
    'es-ES': 'option.speech.es',
    'fr-FR': 'option.speech.fr',
  })
  refreshSelectOptionTexts('recorder-speech-lang', {
    'en-US': 'option.speech.en',
    'zh-CN': 'option.speech.zh',
    'ja-JP': 'option.speech.ja',
    'ko-KR': 'option.speech.ko',
    'es-ES': 'option.speech.es',
    'fr-FR': 'option.speech.fr',
  })

  setAttrIfPresent('.ppt-stack-outline-rail', 'aria-label', 'outline.railAria')
  setAttrIfPresent('#btn-ppt-rail-expand', 'aria-label', 'outline.expandTab')
  setAttrIfPresent('#btn-ppt-rail-expand', 'title', 'outline.expandTab')
  setAttrIfPresent('.panel-resizer-outline-rail', 'title', 'outline.resizerRail')

  document.querySelectorAll('.slide-outline-summary').forEach((el) => {
    const hint = el.querySelector('.slide-outline-hint')
    const summaryText = el.childNodes[0]
    if (el.closest('#slide-outline-wrap-stack')) {
      if (summaryText?.nodeType === Node.TEXT_NODE) summaryText.textContent = t('outline.summary') + ' '
      if (hint) hint.textContent = t('outline.hintStack')
    } else if (el.closest('#slide-outline-wrap-translated')) {
      if (summaryText?.nodeType === Node.TEXT_NODE) summaryText.textContent = t('outline.summary') + ' '
      if (hint) hint.textContent = t('outline.hintTranslated')
    } else if (el.closest('#slide-outline-wrap')) {
      if (summaryText?.nodeType === Node.TEXT_NODE) summaryText.textContent = t('outline.summary') + ' '
      if (hint) hint.textContent = t('outline.hintPanel')
    }
  })

  document.querySelectorAll('.ppt-split-resizer-h').forEach((el) => {
    el.setAttribute('title', t('outline.resizerH'))
  })

  document.querySelectorAll('.header-text-long').forEach((el) => {
    if (el.classList.contains('btn-translate-text')) return
    const h3 = el.closest('h3')
    if (!h3) return
    if (el.closest('.panel-ppt-original')) el.textContent = t('panel.originalLong')
    else if (el.closest('.panel-ppt-translated')) el.textContent = t('panel.translatedLong')
  })
  document.querySelectorAll('.header-text-short').forEach((el) => {
    const h3 = el.closest('h3')
    if (!h3) return
    if (el.closest('.panel-ppt-original')) el.textContent = t('panel.originalShort')
    else if (el.closest('.panel-ppt-translated')) el.textContent = t('panel.translatedShort')
  })

  const uz = document.querySelector('#upload-zone p')
  if (uz) uz.textContent = t('upload.hint')
  setTextIfPresent('#btn-upload', 'upload.choose')

  const tph = document.querySelector('#ppt-translated-body > .placeholder-text p')
  if (tph) tph.textContent = t('translated.placeholder')

  const dlToggle = document.querySelector('#btn-download-toggle .header-text-long')
  if (dlToggle) dlToggle.textContent = t('download.toggle')
  document.querySelectorAll('.download-option').forEach((btn) => {
    if (btn.dataset.mode === 'translated') btn.textContent = t('download.translatedOnly')
    if (btn.dataset.mode === 'bilingual') btn.textContent = t('download.bilingual')
  })

  const translateBtn = document.querySelector('#btn-translate-slide .btn-translate-text')
  if (translateBtn) translateBtn.textContent = t('btn.aiTranslate')
  document.querySelector('#btn-translate-slide')?.setAttribute('title', t('btn.aiTranslate.title'))

  document.querySelectorAll('.tab-btn').forEach((btn) => {
    if (btn.dataset.tab === 'chat') btn.textContent = t('tab.chat')
    if (btn.dataset.tab === 'recorder') btn.textContent = t('tab.recorder')
  })

  const welcome = document.querySelector('#chat-welcome-static .msg-body')
  if (welcome) welcome.innerHTML = t('chat.welcomeHtml')

  setTextIfPresent('#btn-suggest-explain', 'chat.suggestExplain')
  setTextIfPresent('#btn-suggest-summarize', 'chat.suggestSummarize')
  const newbieLbl = document.querySelector('label[for="cb-newbie-mode"]')
  if (newbieLbl) {
    const parts = Array.from(newbieLbl.childNodes)
    const textNode = parts.find((n) => n.nodeType === Node.TEXT_NODE && n.textContent.trim())
    if (textNode) textNode.textContent = ' ' + t('chat.newbieLabel')
    newbieLbl.setAttribute('title', t('chat.newbieTitle'))
  }
  document.querySelector('#chat-input')?.setAttribute('placeholder', t('chat.inputPlaceholder'))
  setTextIfPresent('#btn-send-chat', 'chat.send')

  setTextIfPresent('.recorder-lang-label', 'recorder.langLabel')
  document.querySelector('#recorder-speech-lang')?.setAttribute('title', t('recorder.langTitle'))
  document.querySelector('#recorder-speech-lang')?.setAttribute('aria-label', t('recorder.langAria'))
  const rh = document.querySelector('.recorder-speech-hint')
  if (rh) rh.textContent = t('recorder.hint')
  setTextIfPresent('.transcript-header h4', 'recorder.transcriptTitle')
  setTextIfPresent('#btn-correct', 'recorder.correct')
  document.querySelector('#btn-correct')?.setAttribute('title', t('recorder.correct.title'))
  setTextIfPresent('#btn-save-txt', 'recorder.saveTxt')
  document.querySelector('#btn-save-txt')?.setAttribute('title', t('recorder.saveTxt.title'))
  setTextIfPresent('#btn-save-audio', 'recorder.saveAudio')
  document.querySelector('#btn-save-audio')?.setAttribute('title', t('recorder.saveAudio.title'))

  refreshRecorderButtonLabels()
  refreshTranscriptPlaceholder()
}

export function getTypingIndicatorHtml() {
  return `<div class="chat-typing-indicator" role="status" aria-live="polite" aria-label="${escapeAttr(t('typing.label'))}"><span></span><span></span><span></span></div>`
}

function escapeAttr(s) {
  return String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;')
}

export function refreshRecorderButtonLabels() {
  const btn = document.getElementById('btn-record')
  if (!btn || !window.__recorderIsRecordingFn) return
  const recording = window.__recorderIsRecordingFn()
  btn.innerHTML = recording
    ? `<span class="record-dot"></span>${t('recorder.stop')}`
    : `<span class="record-dot"></span>${t('recorder.start')}`
}

export function registerRecorderStateGetter(fn) {
  window.__recorderIsRecordingFn = fn
}

export function refreshTranscriptPlaceholder() {
  const el = document.getElementById('transcript-text')
  if (!el) return
  const ph = el.querySelector('.placeholder-text')
  if (ph) ph.textContent = t('recorder.placeholder')
}
