const {defineConfig} = require('@playwright/test');
module.exports = defineConfig({
  testDir: './tests/browser', timeout: 45000, workers: 1,
  outputDir: '.cache/browser-results', reporter: [['list']],
  webServer: {command: '.venv312/bin/python tests/browser/serve.py', url: 'http://127.0.0.1:8765/health/ready', timeout: 15000, reuseExistingServer:false},
  use: {baseURL: 'http://127.0.0.1:8765', channel: 'chrome',
        viewport: {width: 1440, height: 1000}, screenshot: 'only-on-failure',
        video: 'on'},
});
