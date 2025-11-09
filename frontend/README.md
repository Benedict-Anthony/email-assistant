# Email Assistant Frontend

A modern, responsive React 19 + TypeScript frontend for the Email Assistant application, built with Tailwind CSS v4.1 and daisyUI.

## 🚀 Features

- **💬 Real-time Chat Interface**: Interactive chat interface for conversing with the AI assistant
- **📊 Google Sheets Integration**: Attach Google Sheets URLs to messages for direct manipulation
- **📱 Fully Responsive Design**: Beautiful UI that works seamlessly on mobile, tablet, and desktop
- **🎨 Modern UI Components**: Built with Tailwind CSS v4.1 and daisyUI for a polished look
- **⚡ Fast Development**: Vite 6.0 for lightning-fast hot module replacement
- **🔍 Code Preview**: Syntax-highlighted code preview for generated Python code
- **💾 Conversation Management**: Track and manage multiple conversations with full history
- **📱 Mobile Support**: Slide-out sidebar drawer for mobile devices

## 🛠️ Tech Stack

- **React 19**: Latest React with concurrent features
- **TypeScript**: Type-safe development
- **Vite 6.0**: Next-generation frontend tooling
- **Tailwind CSS v4.1**: Utility-first CSS framework
- **daisyUI 5.4.5**: Component library for Tailwind CSS
- **lucide-react**: Beautiful icon library

## 📋 Prerequisites

- Node.js 18+ and npm

## 🚀 Getting Started

### Installation

```bash
npm install
```

### Development

```bash
npm run dev
```

The app will be available at `http://localhost:3000`

The development server automatically proxies API requests to `http://localhost:8000` (backend).

### Build

```bash
npm run build
```

The production build will be in the `dist/` directory.

### Preview Production Build

```bash
npm run preview
```

### Lint

```bash
npm run lint
```

## 📁 Project Structure

```
frontend/
├── src/
│   ├── components/          # React components
│   │   ├── ChatInterface.tsx    # Main chat interface
│   │   ├── ConversationList.tsx  # Sidebar conversation list
│   │   ├── MessageBubble.tsx     # Individual message display
│   │   └── CodePreview.tsx       # Code preview component
│   ├── services/
│   │   └── api.ts           # API client for backend communication
│   ├── App.tsx              # Main app component
│   ├── main.tsx             # React entry point
│   └── index.css            # Global styles with Tailwind
├── index.html               # HTML entry point
├── package.json             # Dependencies and scripts
├── tsconfig.json            # TypeScript configuration
├── vite.config.ts           # Vite configuration
└── tailwind.config.ts       # Tailwind CSS configuration
```

## 🎨 UI Components

### ChatInterface

The main chat interface component that handles:

- Message display and scrolling
- Input handling (message and Google Sheets URL)
- Loading states
- Error handling

### ConversationList

Sidebar component for:

- Listing all conversations
- Selecting active conversation
- Creating new conversations
- Displaying conversation metadata

### MessageBubble

Individual message display with:

- User and assistant message styling
- Timestamp display
- File attachment indicators
- Error message styling
- Code preview integration

### CodePreview

Syntax-highlighted code preview with:

- Terminal-style header
- Monospace font
- Dark theme

## 🔌 API Integration

The frontend communicates with the backend API at `/api/v1`. The Vite dev server is configured to proxy API requests to `http://localhost:8000`.

### API Client (`src/services/api.ts`)

The API client provides functions for:

- `startConversation()` - Start a new chat
- `sendMessage()` - Send a message to the AI
- `getConversations()` - List all conversations
- `getConversationHistory()` - Get full conversation history

## 📱 Responsive Design

The application is fully responsive with breakpoints:

- **Mobile** (< 640px): Compact layout with slide-out sidebar
- **Tablet** (640px - 1024px): Medium spacing and layout
- **Desktop** (> 1024px): Full layout with always-visible sidebar

### Mobile Features

- Hamburger menu button in navbar
- Slide-out sidebar drawer
- Touch-friendly button sizes
- Optimized spacing and typography

## 🎨 Styling

The application uses:

- **Tailwind CSS v4.1**: Utility-first CSS framework
- **daisyUI 5.4.5**: Component library with beautiful themes
- **Custom gradients**: Modern gradient backgrounds
- **Smooth animations**: Fade-in and slide animations
- **Responsive typography**: Adaptive text sizes

## 🔧 Configuration

### Vite Configuration (`vite.config.ts`)

- React plugin for JSX support
- Tailwind CSS plugin for v4.1
- API proxy to backend (`/api` → `http://localhost:8000`)

### Tailwind Configuration (`tailwind.config.ts`)

- daisyUI plugin integration
- All daisyUI themes enabled
- Custom content paths

## 🐛 Troubleshooting

### API Connection Issues

- Ensure backend is running on `http://localhost:8000`
- Check browser console for CORS errors
- Verify API proxy configuration in `vite.config.ts`

### Build Errors

- Run `npm install` to ensure all dependencies are installed
- Clear `node_modules` and reinstall if needed
- Check Node.js version (requires 18+)

### TypeScript Errors

- Run `npm run build` to see all type errors
- Ensure all types are properly imported
- Check `tsconfig.json` configuration

## 📚 Related Documentation

- **Main README**: `../README.MD`
- **API Reference**: `../specifications/API_REFERENCE.md`
- **Architecture**: `../specifications/ARCHITECTURE.md`

---

**Built with ❤️ using React 19, TypeScript, and Tailwind CSS**
