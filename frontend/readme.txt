npm create vite@latest biodiversity-app -- --template vue
cd biodiversity-app
npm install leaflet @capacitor/core @capacitor/camera @capacitor/geolocation
npm install -D @capacitor/cli

# Initialize Capacitor
npx cap init "Biodiversity Map" "com.biodiversity.app" --web-dir dist
