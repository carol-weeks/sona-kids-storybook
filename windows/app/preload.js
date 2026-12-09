// SPDX-License-Identifier: GPL-3.0-or-later
const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("AppNative", { isScreenReaderOn: () => ipcRenderer.sendSync("reader") });
