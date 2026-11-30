/**
 * Asterisko Offline Engine (Dexie.js IndexedDB Store & Sync Outbox)
 * Manages local stock balances, recipe lookups, and offline-to-cloud synchronization
 * across Sales POS, Manual Stock Deductions, and Physical Stock Counts.
 */

// 1. Initialize Dexie IndexedDB
const offlineDb = new Dexie('AsteriskoOfflineDB');
offlineDb.version(1).stores({
    stock_items: 'id, name, category, quantity, unit, reorder_point',
    menu_items: 'id, name, category, price',
    outbox: '++id, uuid, action, created_at, status',
    order_history: '++id, order_number, order_type, total_amount, items_count, items_summary, created_at, is_offline'
});

let isSyncInFlight = false;
let legacyMigrationPromise = null;

function formatLocalSqlTimestamp(date = new Date()) {
    const pad = (n) => String(n).padStart(2, '0');
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} `
        + `${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`;
}

function getActiveCsrfToken() {
    return document.querySelector('meta[name="csrf-token"]')?.content
        || document.querySelector('input[name="csrf_token"]')?.value
        || '';
}

function emitOutboxEvent(name, detail = {}) {
    window.dispatchEvent(new CustomEvent(name, { detail }));
}

// 2. Hydrate / Refresh Local IndexedDB with Latest Server Data
async function hydrateLocalDatabase(menuItems = [], stockItems = []) {
    try {
        if (Array.isArray(stockItems) && stockItems.length > 0) {
            await offlineDb.transaction('rw', offlineDb.stock_items, async () => {
                for (const item of stockItems) {
                    await offlineDb.stock_items.put({
                        id: parseInt(item.id, 10),
                        name: item.NAME || item.name || '',
                        category: item.category || 'General',
                        quantity: parseFloat(item.quantity) || 0,
                        unit: item.unit || 'units',
                        reorder_point: parseFloat(item.reorder_point) || 0
                    });
                }
            });
        }

        if (Array.isArray(menuItems) && menuItems.length > 0) {
            await offlineDb.transaction('rw', offlineDb.menu_items, async () => {
                for (const drink of menuItems) {
                    await offlineDb.menu_items.put({
                        id: parseInt(drink.id, 10),
                        name: drink.name,
                        category: drink.category,
                        price: parseFloat(drink.price) || 0,
                        ingredients: drink.ingredients || []
                    });
                }
            });
        }
        console.info('✓ Local IndexedDB hydrated with latest server catalog.');
    } catch (err) {
        console.warn('Could not hydrate local IndexedDB:', err);
    }
}

async function getCachedStockItems() {
    try {
        return await offlineDb.stock_items.orderBy('name').toArray();
    } catch (err) {
        console.warn('Could not read cached stock items from IndexedDB:', err);
        return [];
    }
}

async function updateLocalStockFromSyncResults(syncedResults = []) {
    if (!Array.isArray(syncedResults) || syncedResults.length === 0) return;
    try {
        await offlineDb.transaction('rw', offlineDb.stock_items, async () => {
            for (const res of syncedResults) {
                const itemId = parseInt(res.item_id, 10);
                if (!itemId || res.physical_count === undefined) continue;
                const existing = await offlineDb.stock_items.get(itemId);
                if (existing) {
                    await offlineDb.stock_items.update(itemId, {
                        quantity: parseFloat(res.physical_count)
                    });
                }
            }
        });
    } catch (err) {
        console.warn('Could not update local IndexedDB stock balances:', err);
    }
}

// 3. Queue an Offline Coffee Sale (Deducts stock locally and queues full order for sync)
async function queueOfflineCoffeeOrder(orderData) {
    const uuid = 'ord_' + Date.now() + '_' + Math.random().toString(36).slice(2, 8);
    const timestamp = formatLocalSqlTimestamp();

    const orderRecord = {
        uuid: uuid,
        action: 'coffee_order',
        order_type: 'coffee_drink',
        order_number: orderData.orderNumber || ('ORD-OFFLINE-' + Date.now().toString().slice(-6)),
        items: (orderData.items || []).map(it => ({
            id: parseInt(it.id, 10),
            name: it.name,
            addons_label: it.addonsLabel || it.addons_label || '',
            qty: parseInt(it.qty, 10) || 1,
            price: parseFloat(it.price) || 0,
            ingredients: it.ingredients || []
        })),
        total_amount: parseFloat(orderData.totalAmount) || 0,
        items_count: parseInt(orderData.itemsCount, 10) || 1,
        notes: orderData.notes || 'Offline POS Sale',
        served_by: orderData.servedBy || 'Barista',
        created_at: timestamp,
        status: 'pending'
    };

    await offlineDb.transaction('rw', [offlineDb.stock_items, offlineDb.outbox, offlineDb.order_history], async () => {
        const ingredientDeltas = {};

        for (const item of orderRecord.items) {
            if (Array.isArray(item.ingredients)) {
                for (const ing of item.ingredients) {
                    const sid = parseInt(ing.stock_item_id, 10);
                    const req = (parseFloat(ing.quantity_required) || 0) * (parseInt(item.qty, 10) || 1);
                    if (!sid || req <= 0) continue;
                    if (!ingredientDeltas[sid]) {
                        ingredientDeltas[sid] = {
                            stock_id: sid,
                            deduct: 0,
                            unit: ing.stock_unit || ing.unit,
                            name: ing.stock_name || ''
                        };
                    }
                    ingredientDeltas[sid].deduct += req;
                }
            }
        }

        for (const [sid, delta] of Object.entries(ingredientDeltas)) {
            const stock = await offlineDb.stock_items.get(parseInt(sid, 10));
            if (stock) {
                const updatedQty = Math.max(0, stock.quantity - delta.deduct);
                await offlineDb.stock_items.update(parseInt(sid, 10), { quantity: updatedQty });
            }
        }

        await offlineDb.outbox.add(orderRecord);

        await offlineDb.order_history.add({
            order_number: orderRecord.order_number,
            order_type: 'coffee_drink',
            total_amount: orderRecord.total_amount,
            items_count: orderRecord.items_count,
            items_summary: orderRecord.items.map(i => {
                const label = i.addons_label ? `${i.name} (${i.addons_label})` : i.name;
                return `${i.qty}x ${label}`;
            }).join(', '),
            created_at: timestamp,
            is_offline: true
        });
    });

    await updateOutboxBadge();
    emitOutboxEvent('asterisko:outbox-updated', { action: 'coffee_order' });
    return orderRecord;
}

// 4. Queue an Offline Manual Stock Deduction
async function queueOfflineManualDeduction(deductData) {
    const uuid = 'ded_' + Date.now() + '_' + Math.random().toString(36).slice(2, 8);
    const timestamp = formatLocalSqlTimestamp();

    const record = {
        uuid: uuid,
        action: 'manual_deduction',
        item_id: parseInt(deductData.itemId, 10),
        item_name: deductData.itemName,
        amount: parseFloat(deductData.amount),
        unit: deductData.unit,
        change_type: deductData.changeType || 'deduction',
        reason: deductData.reason || 'Shift quick action (offline)',
        served_by: deductData.servedBy || 'Barista',
        created_at: timestamp,
        status: 'pending'
    };

    await offlineDb.transaction('rw', [offlineDb.stock_items, offlineDb.outbox, offlineDb.order_history], async () => {
        const stock = await offlineDb.stock_items.get(record.item_id);
        if (stock) {
            const newQty = Math.max(0, stock.quantity - record.amount);
            await offlineDb.stock_items.update(record.item_id, { quantity: newQty });
        }

        await offlineDb.outbox.add(record);

        await offlineDb.order_history.add({
            order_number: 'DED-' + Date.now().toString().slice(-6),
            order_type: 'manual_deduction',
            total_amount: 0,
            items_count: 1,
            items_summary: `-${record.amount} ${record.unit} ${record.item_name} (${record.reason})`,
            created_at: timestamp,
            is_offline: true
        });
    });

    await updateOutboxBadge();
    emitOutboxEvent('asterisko:outbox-updated', { action: 'manual_deduction' });
    return record;
}

// 5. Queue an Offline Physical Stock Count Batch (Unified for pages/count.php)
async function queueOfflineStockCount(countPayload) {
    const uuid = countPayload.uuid || ('cnt_' + Date.now() + '_' + Math.random().toString(36).slice(2, 8));
    const timestamp = formatLocalSqlTimestamp();
    const stampedItems = (countPayload.items || []).map(it => ({
        item_id: parseInt(it.item_id, 10),
        physical_count: parseFloat(it.physical_count),
        cached_stock: it.cached_stock !== undefined ? parseFloat(it.cached_stock) : undefined,
        notes: it.notes || '',
        uuid: it.uuid || `${uuid}_i${it.item_id}`
    }));

    const record = {
        uuid: uuid,
        action: 'stock_count',
        acting_user: countPayload.acting_user || 'Barista',
        reason: countPayload.reason || 'Physical stock count',
        supervisor_acknowledged: !!countPayload.supervisor_acknowledged,
        items: stampedItems,
        created_at: timestamp,
        timestamp: countPayload.timestamp || new Date().toISOString(),
        status: 'pending'
    };

    await offlineDb.transaction('rw', [offlineDb.stock_items, offlineDb.outbox], async () => {
        for (const it of stampedItems) {
            const stock = await offlineDb.stock_items.get(it.item_id);
            if (stock && !Number.isNaN(it.physical_count)) {
                await offlineDb.stock_items.update(it.item_id, { quantity: it.physical_count });
            }
        }
        await offlineDb.outbox.add(record);
    });

    await updateOutboxBadge();
    emitOutboxEvent('asterisko:outbox-updated', { action: 'stock_count' });
    return record;
}

async function getPendingOutboxEntries(actionFilter = null) {
    try {
        const allPending = await offlineDb.outbox.where('status').equals('pending').toArray();
        if (!actionFilter) return allPending;
        return allPending.filter(entry => entry.action === actionFilter);
    } catch (err) {
        return [];
    }
}

async function clearPendingOutboxEntries(actionFilter = null) {
    try {
        const entries = await getPendingOutboxEntries(actionFilter);
        if (entries.length === 0) return 0;
        const ids = entries.map(e => e.id);
        await offlineDb.outbox.bulkDelete(ids);
        await updateOutboxBadge();
        emitOutboxEvent('asterisko:outbox-updated', { action: actionFilter || 'all', cleared: ids.length });
        return ids.length;
    } catch (err) {
        console.warn('Could not clear outbox entries:', err);
        return 0;
    }
}

// One-time migration from legacy localStorage count queue into Dexie IndexedDB (singleton to prevent races)
function migrateLegacyCountQueue() {
    if (legacyMigrationPromise) {
        return legacyMigrationPromise;
    }
    legacyMigrationPromise = (async () => {
        try {
            const rawQueue = localStorage.getItem('asterisko_offline_sync_queue');
            if (rawQueue !== null) {
                // Remove synchronously before awaiting IndexedDB writes so concurrent callers cannot double-migrate
                localStorage.removeItem('asterisko_offline_sync_queue');
                const parsed = JSON.parse(rawQueue);
                if (Array.isArray(parsed) && parsed.length > 0) {
                    for (const legacyEntry of parsed) {
                        if (legacyEntry && Array.isArray(legacyEntry.items) && legacyEntry.items.length > 0) {
                            await queueOfflineStockCount(legacyEntry);
                        }
                    }
                }
            }
            if (localStorage.getItem('asterisko_cached_stock_items') !== null) {
                localStorage.removeItem('asterisko_cached_stock_items');
            }
        } catch (err) {
            console.warn('Legacy count queue migration skipped:', err);
        }
    })();
    return legacyMigrationPromise;
}

// 6. Sync Outbox to Cloud Server (api/sync.php)
async function syncOfflineOutbox(options = {}) {
    if (!navigator.onLine) {
        console.log('[Sync] Offline: sync postponed until internet reconnects.');
        return { synced: 0, pending: await getPendingOutboxCount(), results: [] };
    }

    if (isSyncInFlight) {
        return { synced: 0, pending: await getPendingOutboxCount(), skipped: true, results: [] };
    }

    const pending = await offlineDb.outbox.where('status').equals('pending').toArray();
    if (pending.length === 0) {
        await updateOutboxBadge(false);
        return { synced: 0, pending: 0, results: [] };
    }

    isSyncInFlight = true;
    const csrfToken = options.csrfToken || getActiveCsrfToken();
    console.log(`[Sync] Attempting to synchronize ${pending.length} outbox items to cloud...`);

    const orderEntries = pending.filter(e => e.action === 'coffee_order');
    const deductionEntries = pending.filter(e => e.action === 'manual_deduction');
    const countEntries = pending.filter(e => e.action === 'stock_count');

    let syncedEntriesCount = 0;
    let lastError = null;
    const collectedResults = [];

    try {
        await updateOutboxBadge(true);

        // 6a. Sync Coffee Sales Orders (creates coffee_orders, coffee_order_items, sales_records, stock deductions & audit_logs)
        const ORDER_CHUNK_SIZE = 10;
        for (let i = 0; i < orderEntries.length; i += ORDER_CHUNK_SIZE) {
            const chunk = orderEntries.slice(i, i + ORDER_CHUNK_SIZE);
            const ordersPayload = chunk.map(entry => ({
                uuid: entry.uuid,
                order_number: entry.order_number,
                order_type: entry.order_type || 'coffee_drink',
                items: entry.items || [],
                total_amount: entry.total_amount || 0,
                items_count: entry.items_count || 1,
                notes: entry.notes || 'Offline POS Sale',
                served_by: entry.served_by || 'Barista',
                created_at: entry.created_at
            }));

            const response = await fetch('/api/sync.php', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Accept': 'application/json',
                    'X-CSRF-Token': csrfToken
                },
                body: JSON.stringify({
                    reason: 'Offline POS Sales Outbox Sync',
                    orders: ordersPayload
                })
            });

            const data = await response.json().catch(() => ({ error: 'Sync endpoint error' }));
            if (!response.ok || !data.success) {
                lastError = data;
                console.warn('[Sync] Server rejected offline sales chunk:', data);
                break;
            }

            if (Array.isArray(data.results) && data.results.length > 0) {
                collectedResults.push(...data.results);
                await updateLocalStockFromSyncResults(data.results);
            }
            for (const entry of chunk) {
                await offlineDb.outbox.update(entry.id, { status: 'synced' });
                syncedEntriesCount++;
            }
        }

        // 6b. Sync Manual Stock Deductions
        if (deductionEntries.length > 0) {
            const DED_CHUNK_SIZE = 50;
            for (let i = 0; i < deductionEntries.length; i += DED_CHUNK_SIZE) {
                const chunk = deductionEntries.slice(i, i + DED_CHUNK_SIZE);
                const itemsPayload = chunk.map(entry => ({
                    uuid: entry.uuid,
                    item_id: entry.item_id,
                    amount: entry.amount,
                    change_type: entry.change_type || 'deduction',
                    reason: entry.reason
                }));

                const response = await fetch('/api/sync.php', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'Accept': 'application/json',
                        'X-CSRF-Token': csrfToken
                    },
                    body: JSON.stringify({
                        reason: 'Offline Manual Deductions Outbox Sync',
                        items: itemsPayload
                    })
                });

                const data = await response.json().catch(() => ({ error: 'Sync endpoint error' }));
                if (!response.ok || !data.success) {
                    lastError = data;
                    console.warn('[Sync] Server rejected manual deductions chunk:', data);
                    break;
                }

                if (Array.isArray(data.results)) {
                    collectedResults.push(...data.results);
                    await updateLocalStockFromSyncResults(data.results);
                }
                for (const entry of chunk) {
                    await offlineDb.outbox.update(entry.id, { status: 'synced' });
                    syncedEntriesCount++;
                }
            }
        }

        // 6c. Sync Physical Stock Count Batches (each batch preserves its own shift reason & supervisor_acknowledged flag)
        for (const entry of countEntries) {
            const response = await fetch('/api/sync.php', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Accept': 'application/json',
                    'X-CSRF-Token': csrfToken
                },
                body: JSON.stringify({
                    acting_user: entry.acting_user || 'Barista',
                    reason: entry.reason || 'Physical stock count',
                    supervisor_acknowledged: !!entry.supervisor_acknowledged,
                    items: entry.items || [],
                    timestamp: entry.timestamp || entry.created_at
                })
            });

            const data = await response.json().catch(() => ({ error: 'Sync endpoint error' }));
            if (!response.ok || !data.success) {
                lastError = data;
                console.warn('[Sync] Server rejected stock count batch:', data);
                continue;
            }

            if (Array.isArray(data.results)) {
                collectedResults.push(...data.results);
                await updateLocalStockFromSyncResults(data.results);
            }
            await offlineDb.outbox.update(entry.id, { status: 'synced' });
            syncedEntriesCount++;
        }

        const remainingPending = await getPendingOutboxCount();
        await updateOutboxBadge(false);

        if (syncedEntriesCount > 0) {
            console.info(`✓ Synchronized ${syncedEntriesCount} offline record(s) to cloud.`);
            showOfflineToast(`✓ ${syncedEntriesCount} offline record(s) synchronized with cloud server!`, 'success');
            emitOutboxEvent('asterisko:outbox-synced', {
                synced: syncedEntriesCount,
                pending: remainingPending,
                results: collectedResults
            });
        } else if (lastError) {
            const errMsg = lastError.error || lastError.message || 'Offline sync failed. Refresh or sign in again.';
            showOfflineToast(`⚠️ ${errMsg}`, 'warning');
        }
        emitOutboxEvent('asterisko:outbox-updated', { synced: syncedEntriesCount, pending: remainingPending });

        return {
            synced: syncedEntriesCount,
            pending: remainingPending,
            results: collectedResults,
            error: lastError
        };
    } catch (networkErr) {
        console.warn('[Sync] Network error during outbox sync:', networkErr);
        await updateOutboxBadge(false);
        return {
            synced: syncedEntriesCount,
            pending: await getPendingOutboxCount(),
            results: collectedResults,
            error: networkErr
        };
    } finally {
        isSyncInFlight = false;
    }
}

// 7. Helpers & Connectivity Watcher
async function getPendingOutboxCount() {
    try {
        return await offlineDb.outbox.where('status').equals('pending').count();
    } catch (e) {
        return 0;
    }
}

async function updateOutboxBadge(isSyncing = false) {
    const targets = [
        document.getElementById('global-connectivity-pill'),
        document.getElementById('offline-sync-badge')
    ];

    const count = await getPendingOutboxCount();
    const isOnline = navigator.onLine;

    targets.forEach(pill => {
        if (!pill) return;

        if (!isOnline) {
            pill.className = "inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-amber-100 text-amber-900 dark:bg-amber-950/70 dark:text-amber-300 border border-amber-300 dark:border-amber-700/60 shadow-sm cursor-pointer select-none transition-all";
            pill.innerHTML = `<span class="w-2 h-2 rounded-full bg-amber-500 animate-pulse"></span><span>Offline ${count > 0 ? `(${count} queued)` : ''}</span>`;
            pill.title = "Offline Mode: Transactions saved in local IndexedDB. Click to test reconnection.";
        } else if (isSyncing || count > 0) {
            pill.className = "inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-blue-50 text-blue-800 dark:bg-blue-950/60 dark:text-blue-300 border border-blue-200 dark:border-blue-700/60 shadow-sm cursor-pointer select-none transition-all";
            pill.innerHTML = `<span class="w-2 h-2 rounded-full bg-blue-500 animate-ping"></span><span>Syncing ${count > 0 ? `(${count})` : ''}</span>`;
            pill.title = "Syncing local outbox to cloud server...";
        } else {
            pill.className = "inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300 border border-emerald-200/80 dark:border-emerald-800/40 shadow-sm cursor-pointer select-none transition-all";
            pill.innerHTML = `<span class="w-2 h-2 rounded-full bg-emerald-500"></span><span class="hidden sm:inline">Online (Synced)</span><span class="sm:hidden">Online</span>`;
            pill.title = "Connected to cloud server. Click to force check sync.";
        }

        pill.onclick = () => {
            pill.classList.add('opacity-75');
            syncOfflineOutbox().finally(() => pill.classList.remove('opacity-75'));
        };
    });
}

// 8. Active End-to-End Heartbeat & Auto-Reconnection
async function checkConnectivityHeartbeat() {
    try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 3500);
        const res = await fetch('/api/ping.php', { method: 'GET', cache: 'no-store', signal: controller.signal });
        clearTimeout(timeoutId);
        if (res.ok) {
            const count = await getPendingOutboxCount();
            if (count > 0) {
                syncOfflineOutbox();
            } else {
                updateOutboxBadge(false);
            }
            return true;
        }
    } catch (e) {}

    updateOutboxBadge(false);
    return false;
}

setInterval(checkConnectivityHeartbeat, 20000);

function showOfflineToast(message, type = 'info') {
    const existing = document.getElementById('offline-toast-notification');
    if (existing) existing.remove();

    const toast = document.createElement('div');
    toast.id = 'offline-toast-notification';
    const bgClass = type === 'success'
        ? 'bg-emerald-600 text-white'
        : (type === 'warning' ? 'bg-amber-600 text-white' : 'bg-slate-900 text-white');

    toast.className = `fixed bottom-5 right-5 z-50 px-4 py-3 rounded-2xl shadow-2xl text-xs font-bold flex items-center gap-2.5 ${bgClass} transition-all transform animate-bounce`;
    toast.innerHTML = `<span>${type === 'success' ? '✓' : (type === 'warning' ? '⚠️' : 'ℹ️')}</span> <span>${message}</span>`;
    document.body.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        setTimeout(() => toast.remove(), 400);
    }, 4000);
}

// 9. Auto-detect online/offline events & Background Sync
window.addEventListener('online', () => {
    console.info('[Network] Back online! Auto-syncing outbox...');
    showOfflineToast('Internet connection restored. Synchronizing outbox...', 'info');
    updateOutboxBadge();
    syncOfflineOutbox();
});

window.addEventListener('offline', () => {
    console.warn('[Network] Disconnected. Running in Offline-First Mode.');
    showOfflineToast('Internet lost. Operating in Offline Mode (saved locally in IndexedDB).', 'warning');
    updateOutboxBadge();
});

if ('serviceWorker' in navigator && 'SyncManager' in window) {
    navigator.serviceWorker.ready.then(reg => {
        return reg.sync.register('asterisko-outbox-sync');
    }).catch(err => console.log('[SW] Background sync registration skipped:', err));
}

if ('serviceWorker' in navigator) {
    navigator.serviceWorker.addEventListener('message', event => {
        if (event.data && event.data.type === 'TRIGGER_OUTBOX_SYNC') {
            syncOfflineOutbox();
        }
    });
}

document.addEventListener('DOMContentLoaded', async () => {
    await migrateLegacyCountQueue();
    await updateOutboxBadge();
    if (navigator.onLine) {
        syncOfflineOutbox();
    }
});
