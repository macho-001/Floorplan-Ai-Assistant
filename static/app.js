// Global state
// let currentImageId = null;
// let currentImages = {
//     segmented: null,
//     detected: null
// };

// DOM Elements
const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const uploadStatus = document.getElementById('uploadStatus');
const imageDisplay = document.getElementById('imageDisplay');
const chatMessages = document.getElementById('chatMessages');
const chatForm = document.getElementById('chatForm');
const chatInput = document.getElementById('chatInput');



// File Upload Handling
dropZone.addEventListener('click', () => fileInput.click());

dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.classList.add('drag-over');
});

dropZone.addEventListener('dragleave', () => {
    dropZone.classList.remove('drag-over');
});

// dropZone.addEventListener('drop', (e) => {
//     e.preventDefault();
//     dropZone.classList.remove('drag-over');
    
//     const files = e.dataTransfer.files;
//     if (files.length > 0) {
//         handleFileUpload(files[0]);
//     }
// });
dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('drag-over');

    const files = Array.from(e.dataTransfer.files);
    if (files.length > 0) {
        handleFileUpload(files);
    }
});

fileInput.addEventListener('change', (e) => {
    const files = Array.from(e.target.files);
    if (files.length > 0) {
        handleFileUpload(files);
    }
});

// fileInput.addEventListener('change', (e) => {
//     if (e.target.files.length > 0) {
//         handleFileUpload(e.target.files[0]);
//     }
// });

// function displayBatchResults(visuals) {
//     imageDisplay.classList.remove('hidden');
//     const container = document.getElementById('batchImagesContainer');
//     container.innerHTML = '';

//     visuals.forEach(imgName => {
//         const imgEl = document.createElement('img');
//         imgEl.src = `/images/${imgName}?t=${Date.now()}`;
//         imgEl.className = 'max-w-[200px] rounded-lg shadow m-2';
//         container.appendChild(imgEl);
//     });
// }

// async function handleFileUpload(file) {
//     // Validate file type
//     const validTypes = ['image/png', 'image/jpeg', 'image/jpg', 'image/bmp', 'image/tiff'];
//     if (!validTypes.includes(file.type)) {
//         showUploadStatus('Invalid file type. Please upload a PNG, JPG, JPEG, BMP, or TIF file.', 'error');
//         showUploadToast('Invalid file type. Please upload a PNG, JPG, JPEG, BMP, or TIF file.', 'error');
//         return;
//     }

//     // Validate file size (16MB)
//     if (file.size > 16 * 1024 * 1024) {
//         showUploadStatus('File too large. Maximum size is 16MB.', 'error');
//         showUploadToast('File too large. Maximum size is 16MB.', 'error');
//         return;
//     }

//     showUploadStatus('Uploading and processing floorplan...', 'loading');
//     showUploadToast('Uploading and processing floorplan...', 'loading');

//     const formData = new FormData();
//     formData.append('file', file);

//     try {
//         const response = await fetch('/api/upload', {
//             method: 'POST',
//             body: formData
//         });

//         const data = await response.json();

//         if (data.success) {
//             currentImageId = data.image_id;
//             currentImages.segmented = `/images/${data.segmented_image}`;
//             currentImages.detected = `/images/${data.detected_image}`;

//             showUploadStatus('Processing complete!', 'success');
//             showUploadToast('Processing complete!', 'success');
//             displayResults(data);
            
//             // Add success message to chat
//             addMessage('assistant', `Great! I've processed your floorplan. I found ${data.stats.total_rooms} rooms and ${data.stats.total_symbols} symbols. What would you like to know?`);
//         } else {
//             showUploadStatus(data.error || 'Upload failed', 'error');
//             showUploadToast(data.error || 'Upload failed', 'error');
//         }
//     } catch (error) {
//         showUploadStatus('Error uploading file: ' + error.message, 'error');
//         showUploadToast('Error uploading file: ' + error.message, 'error');
//     }
// }
// first working for batch
async function handleFileUpload(files) {
    if (!files || files.length === 0) return;

    const validTypes = ['image/png', 'image/jpeg', 'image/jpg', 'image/bmp', 'image/tiff'];

    // Validate all files first
    for (let file of files) {
        if (!validTypes.includes(file.type)) {
            showUploadToast(`Invalid file type: ${file.name}`, 'error');
            return;
        }
        if (file.size > 16 * 1024 * 1024) {
            showUploadToast(`File too large: ${file.name}`, 'error');
            return;
        }
    }

    showUploadToast('Uploading and processing floorplan(s)...', 'loading');

    const formData = new FormData();
    // Append files as 'file' (if your backend expects 'file' per file like single upload)
    for (let file of files) {
        formData.append('file', file);
    }

    try {
        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (data.success) {
            // If multiple images returned, display first one by default
            // const first = data.images[0] || data; // fallback for single image
            // currentImageId = first.image_id;
            // currentImages.segmented = `/images/${first.segmented_image}`;
            // currentImages.detected = `/images/${first.detected_image}`;
            // displayResults(first);
            batchImages = data.images || [];
            currentIndex = 0;
            currentView = 'segmented';

            updateMainImage();
            imageDisplay.classList.remove('hidden');

            addMessage(
            'assistant',
            `Processed ${batchImages.length} floorplan(s). I am ready to assist you with queries related to these floorplans`
            );
            loadStatistics();
            showUploadToast('Processing complete!', 'success');
            

            // Add assistant message for all processed images
            const totalImages = data.images?.length || 1;
            // addMessage('assistant', `Processed ${totalImages} floorplan(s). First image: ${first.stats.total_rooms} rooms, ${first.stats.total_symbols} symbols.`);

            // Display all images in gallery (optional)
            // if (data.images?.length > 1) {
            //     displayBatchResults(data.images);
            // }
        } else {
            showUploadToast(data.error || 'Upload failed', 'error');
        }

    } catch (error) {
        showUploadToast('Error uploading file(s): ' + error.message, 'error');
    }
    hideUploadToast();
}

function updateMainImage() {
    if (!batchImages.length) return;

    const img = batchImages[currentIndex];
    const resultImage = document.getElementById('resultImage');
    const timestamp = Date.now();

    if (currentView === 'segmented') {
        resultImage.src = `/images/${img.segmented_image}?t=${timestamp}`;
    } else {
        resultImage.src = `/images/${img.detected_image}?t=${timestamp}`;
    }

    updateToggleButtons();
    updateImageCounter();
}


// Display all images (segmented + detected) in gallery
// function displayBatchResults(images) {
//     const container = document.getElementById('batchImagesContainer');
//     container.innerHTML = '';

//     images.forEach(img => {
//         const segEl = document.createElement('img');
//         segEl.src = `/images/${img.segmented_image}?t=${Date.now()}`;
//         segEl.className = 'max-w-[200px] rounded-lg shadow m-2';
//         container.appendChild(segEl);

//         const detEl = document.createElement('img');
//         detEl.src = `/images/${img.detected_image}?t=${Date.now()}`;
//         detEl.className = 'max-w-[200px] rounded-lg shadow m-2';
//         container.appendChild(detEl);
//     });

//     imageDisplay.classList.remove('hidden');
// }


function displayResults(data) {
    imageDisplay.classList.remove('hidden');
    
    // Show segmented image by default
    showImage('segmented');
    
    // Load statistics AFTER image is displayed
    loadStatistics();
}

// function showImage(type) {
//     const resultImage = document.getElementById('resultImage');
//     const btnSegmented = document.getElementById('btnSegmented');
//     const btnDetected = document.getElementById('btnDetected');

//     // Add timestamp to prevent caching
//     const timestamp = new Date().getTime();

//     if (type === 'segmented') {
//         resultImage.src = currentImages.segmented + '?t=' + timestamp;
//         btnSegmented.className = 'px-3 py-1 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 transition duration-200';
//         btnDetected.className = 'px-3 py-1 bg-gray-200 text-gray-700 text-sm rounded-lg hover:bg-gray-300 transition duration-200';
//     } else {
//         resultImage.src = currentImages.detected + '?t=' + timestamp;
//         btnDetected.className = 'px-3 py-1 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 transition duration-200';
//         btnSegmented.className = 'px-3 py-1 bg-gray-200 text-gray-700 text-sm rounded-lg hover:bg-gray-300 transition duration-200';
//     }
// }
function showImage(type) {
    currentView = type;
    updateMainImage();
}

function updateToggleButtons() {
    const btnSegmented = document.getElementById('btnSegmented');
    const btnDetected = document.getElementById('btnDetected');

    if (currentView === 'segmented') {
        btnSegmented.className = 'px-3 py-1 bg-blue-600 text-white text-sm rounded-lg';
        btnDetected.className = 'px-3 py-1 bg-gray-200 text-gray-700 text-sm rounded-lg';
    } else {
        btnDetected.className = 'px-3 py-1 bg-blue-600 text-white text-sm rounded-lg';
        btnSegmented.className = 'px-3 py-1 bg-gray-200 text-gray-700 text-sm rounded-lg';
    }
}

// Statistics Table Loading Function
async function loadStatistics() {
    const statsTableContainer = document.getElementById('statsTableContainer');
    const statsTableBody = document.getElementById('statsTableBody');
    
    // Show the table container
    statsTableContainer.classList.remove('hidden');
    
    // Show loading state
    statsTableBody.innerHTML = `
        <tr>
            <td colspan="2" class="px-6 py-8 text-center">
                <div class="flex justify-center">
                    <div class="spinner"></div>
                </div>
            </td>
        </tr>
    `;

    try {
        const response = await fetch('/api/stats');
        const data = await response.json();

        if (data.success) {
            const stats = data.stats;
            displayStatisticsTable(stats);
        } else {
            statsTableBody.innerHTML = `
                <tr>
                    <td colspan="2" class="px-6 py-4 text-center text-red-600">
                        Error loading statistics
                    </td>
                </tr>
            `;
        }
    } catch (error) {
        console.error('Error loading statistics:', error);
        statsTableBody.innerHTML = `
            <tr>
                <td colspan="2" class="px-6 py-4 text-center text-red-600">
                    Failed to load statistics
                </td>
            </tr>
        `;
    }
}

function displayStatisticsTable(stats) {
    const statsTableBody = document.getElementById('statsTableBody');
    
    statsTableBody.innerHTML = `
        <!-- Summary -->
        <tr class="hover:bg-gray-50 transition">
            <td class="px-6 py-4 text-gray-600 font-medium w-1/3">Total FloorPlans</td>
            <td class="px-6 py-4 text-gray-900 font-semibold">${stats.total_floorplans || 0}</td>
        </tr>

        <tr class="hover:bg-gray-50 transition">
            <td class="px-6 py-4 text-gray-600 font-medium">Total Rooms</td>
            <td class="px-6 py-4 text-gray-900 font-semibold">${stats.total_rooms || 0}</td>
        </tr>

        <tr class="hover:bg-gray-50 transition">
            <td class="px-6 py-4 text-gray-600 font-medium">Total Symbols</td>
            <td class="px-6 py-4 text-gray-900 font-semibold">${stats.total_symbols || 0}</td>
        </tr>

        <!-- Section Divider -->
        <tr>
            <td colspan="2" class="px-6 py-3 bg-gray-50 text-xs font-semibold text-gray-500 uppercase tracking-wider">
                Room Classification
            </td>
        </tr>

        <tr class="hover:bg-gray-50 transition">
            <td class="px-6 py-4 text-gray-600 font-medium">Room Types</td>
            <td class="px-6 py-4">
                <div class="flex flex-wrap gap-2">
                    ${(stats.room_types || []).map(type =>
                        `<span class="px-2.5 py-1 rounded-md text-xs font-medium bg-blue-50 text-blue-700 border border-blue-100">
                            ${type}
                        </span>`
                    ).join('')}
                </div>
            </td>
        </tr>

        <!-- Section Divider -->
        <tr>
            <td colspan="2" class="px-6 py-3 bg-gray-50 text-xs font-semibold text-gray-500 uppercase tracking-wider">
                Symbol Classification
            </td>
        </tr>

        <tr class="hover:bg-gray-50 transition">
            <td class="px-6 py-4 text-gray-600 font-medium">Symbol Types</td>
            <td class="px-6 py-4">
                <div class="flex flex-wrap gap-2">
                    ${(stats.symbol_types || []).map(type =>
                        `<span class="px-2.5 py-1 rounded-md text-xs font-medium bg-green-50 text-green-700 border border-green-100">
                            ${type}
                        </span>`
                    ).join('')}
                </div>
            </td>
        </tr>
    `;
}

// Chat Handling
chatForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const question = chatInput.value.trim();
    if (!question) return;

    // Add user message
    addMessage('user', question);
    chatInput.value = '';

    // Show loading message
    const loadingId = addMessage('assistant', 'Thinking...', true);

    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ question })
        });

        const data = await response.json();

        // Remove loading message
        document.getElementById(loadingId).remove();

        // Add assistant response
        addMessage('assistant', data.answer || 'Sorry, I could not process that question.');
    } catch (error) {
        document.getElementById(loadingId).remove();
        addMessage('assistant', 'Sorry, there was an error processing your question. Please try again.');
    }
});

function addMessage(sender, text, isLoading = false) {
    const messageId = `msg-${Date.now()}`;
    const isUser = sender === 'user';
    
    const messageHTML = `
        <div id="${messageId}" class="chat-message">
            <div class="flex items-start space-x-3 ${isUser ? 'flex-row-reverse space-x-reverse' : ''}">
                <div class="flex-shrink-0 w-8 h-8 ${isUser ? 'bg-blue-600' : 'bg-blue-100'} rounded-full flex items-center justify-center">
                    ${isUser ? 
                        '<svg class="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"/></svg>' :
                        '<svg class="w-5 h-5 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z"/></svg>'
                    }
                </div>
                <div class="flex-1 ${isUser ? 'bg-blue-600 text-white' : 'bg-gray-50 text-gray-700'} rounded-lg p-4 max-w-[80%]">
                    ${isLoading ? 
                        '<div class="flex items-center space-x-2"><div class="spinner"></div><span class="text-sm">Thinking...</span></div>' :
                        `<p class="text-sm whitespace-pre-wrap">${escapeHtml(text)}</p>`
                    }
                </div>
            </div>
        </div>
    `;

    chatMessages.insertAdjacentHTML('beforeend', messageHTML);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    
    return messageId;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function showUploadToast(message, type = 'info') {
    const toast = document.getElementById('uploadStatus');

    const styles = {
        info: 'bg-blue-50 text-blue-800 border-blue-200',
        success: 'bg-green-50 text-green-800 border-green-200',
        error: 'bg-red-50 text-red-800 border-red-200',
        loading: 'bg-yellow-50 text-yellow-800 border-yellow-200'
    };

    toast.className = `
        fixed top-6 right-6 z-50 max-w-sm px-4 py-3 rounded-lg shadow-lg border text-sm
        ${styles[type] || styles.info}
    `;

    toast.innerHTML = message;
    toast.classList.remove('hidden');
}

function hideUploadToast(delay = 3000) {
    const toast = document.getElementById('uploadStatus');
    setTimeout(() => {
        toast.classList.add('hidden');
    }, delay);
}

function nextImage() {
    if (currentIndex < batchImages.length - 1) {
        currentIndex++;
        updateMainImage();
    }
}

function prevImage() {
    if (currentIndex > 0) {
        currentIndex--;
        updateMainImage();
    }
}

function updateImageCounter() {
    const el = document.getElementById('imageCounter');
    el.textContent = `Image ${currentIndex + 1} of ${batchImages.length}`;
}