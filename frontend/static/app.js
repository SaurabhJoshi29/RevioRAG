let activeVideoId = null;

async function checkApi() {
  const status = document.querySelector('#api-status');
  const detail = document.querySelector('#api-detail');

  try {
    const response = await fetch('/api/health');
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const result = await response.json();
    status.textContent = `${result.app} backend is connected`;
    detail.textContent = 'Frontend and FastAPI are talking. Paste a YouTube URL to fetch available captions.';
    document.querySelector('.status-dot').style.background = '#2d9b70';
  } catch (error) {
    status.textContent = 'Could not reach the backend';
    detail.textContent = 'Start FastAPI from the project folder, then refresh this page.';
    document.querySelector('.status-dot').style.background = '#d56a59';
  }
}

async function submitVideoUrl(event) {
  event.preventDefault();

  const input = document.querySelector('#video-url');
  const button = document.querySelector('#analyze-button');
  const result = document.querySelector('#video-result');
  const preview = document.querySelector('#transcript-preview');
  button.disabled = true;
  button.textContent = 'Indexing video…';
  result.textContent = 'Fetching captions, creating embeddings, and saving searchable chunks…';
  preview.replaceChildren();
  preview.hidden = true;

  try {
    const validationResponse = await fetch('/api/videos', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ video_url: input.value }),
    });
    const validation = await validationResponse.json();
    if (!validationResponse.ok) {
      throw new Error(validation.detail || 'Could not validate this link.');
    }

    const transcriptResponse = await fetch(`/api/videos/${encodeURIComponent(validation.video_id)}/transcript`, {
      method: 'POST',
    });
    const transcript = await transcriptResponse.json();
    if (!transcriptResponse.ok) {
      throw new Error(transcript.detail || 'Could not retrieve captions.');
    }

    result.textContent = transcript.cached
      ? transcript.caption_count_known
        ? `Loaded the saved index: ${transcript.chunks_stored} chunks from ${transcript.snippet_count} caption segments (${transcript.language}). Video ID: ${transcript.video_id}.`
        : `Reused ${transcript.chunks_stored} existing chunks for video ${transcript.video_id}.`
      : `Saved ${transcript.chunks_stored} searchable chunks from ${transcript.snippet_count} caption segments (${transcript.language}). Video ID: ${transcript.video_id}.`;
    for (const snippet of transcript.snippets.slice(0, 5)) {
      const item = document.createElement('li');
      const timestamp = document.createElement('span');
      const text = document.createElement('span');
      timestamp.className = 'caption-time';
      timestamp.textContent = formatTimestamp(snippet.start);
      text.textContent = snippet.text;
      item.append(timestamp, text);
      preview.append(item);
    }
    preview.hidden = transcript.snippets.length === 0;
    activeVideoId = transcript.video_id;
    document.querySelector('#qa-card').hidden = false;
    document.querySelector('#question-input').disabled = false;
    document.querySelector('#ask-button').disabled = false;
    document.querySelector('#answer-status').textContent = 'This video is indexed. Ask a question about its content.';

    const summaryCard = document.querySelector('#summary-card');
    const summaryStatus = document.querySelector('#summary-status');
    const summaryText = document.querySelector('#summary-text');
    const topicList = document.querySelector('#topic-list');
    summaryCard.hidden = false;
    summaryStatus.textContent = 'Generating a summary and identifying topics with your local Qwen model…';
    summaryText.textContent = '';
    topicList.replaceChildren();

    try {
      const summaryResponse = await fetch(`/api/videos/${encodeURIComponent(activeVideoId)}/summary`, {
        method: 'POST',
      });
      const summary = await summaryResponse.json();
      if (!summaryResponse.ok) throw new Error(summary.detail || 'Could not create a summary.');

      summaryStatus.textContent = summary.cached
        ? 'Loaded the saved summary and topics.'
        : 'Summary based on the indexed transcript.';
      summaryText.textContent = summary.summary;
      for (const topic of summary.topics) {
        const item = document.createElement('li');
        const link = document.createElement('a');
        const description = document.createElement('p');
        const seconds = Math.floor(topic.start_seconds);
        link.href = `https://www.youtube.com/watch?v=${encodeURIComponent(activeVideoId)}&t=${seconds}s`;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        link.textContent = `${topic.title} · ${formatTimestamp(seconds)}`;
        description.textContent = topic.description;
        item.append(link, description);
        topicList.append(item);
      }
    } catch (summaryError) {
      summaryStatus.textContent = summaryError.message || 'Could not create the summary.';
    }
  } catch (error) {
    result.textContent = error.message || 'Could not reach the backend.';
  } finally {
    button.disabled = false;
    button.textContent = 'Index video';
  }
}

async function submitQuestion(event) {
  event.preventDefault();

  const input = document.querySelector('#question-input');
  const button = document.querySelector('#ask-button');
  const status = document.querySelector('#answer-status');
  const answerText = document.querySelector('#answer-text');
  const sources = document.querySelector('#answer-sources');
  button.disabled = true;
  button.textContent = 'Thinking…';
  status.textContent = 'Searching the transcript and asking your local Qwen model…';
  answerText.textContent = '';
  sources.replaceChildren();

  try {
    const response = await fetch(`/api/videos/${encodeURIComponent(activeVideoId)}/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: input.value }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || 'Could not answer this question.');

    answerText.textContent = data.answer;
    status.textContent = 'Answer based on the closest transcript passages:';
    data.sources.forEach((source, index) => {
      const item = document.createElement('li');
      const link = document.createElement('a');
      const excerpt = document.createElement('p');
      const timestamp = Math.floor(source.start_seconds);
      link.href = `https://www.youtube.com/watch?v=${encodeURIComponent(activeVideoId)}&t=${timestamp}s`;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      link.textContent = `[${index + 1}] Open at ${formatTimestamp(timestamp)}`;
      excerpt.textContent = source.text;
      item.append(link, excerpt);
      sources.append(item);
    });
  } catch (error) {
    status.textContent = error.message || 'Could not reach the backend or local model.';
  } finally {
    button.disabled = false;
    button.textContent = 'Ask question';
  }
}

function formatTimestamp(seconds) {
  const totalSeconds = Math.floor(seconds);
  const minutes = Math.floor(totalSeconds / 60);
  const remainingSeconds = String(totalSeconds % 60).padStart(2, '0');
  return `${minutes}:${remainingSeconds}`;
}

document.querySelector('#video-form').addEventListener('submit', submitVideoUrl);
document.querySelector('#question-form').addEventListener('submit', submitQuestion);
checkApi();
