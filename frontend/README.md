# Email Assistant Frontend

A modern, responsive React 19 + TypeScript frontend for the Email Assistant application, built with Tailwind CSS v4.1 and daisyUI.

## 🚀 Features

- **💬 Real-time Chat Interface**: Interactive chat interface for conversing with the AI assistant
- **📊 Auto Sheet Detection**: Paste a Google Sheets link anywhere in your message and the assistant will remember it
- **📱 Fully Responsive Design**: Beautiful UI that works seamlessly on mobile, tablet, and desktop
- **🎨 Modern UI Components**: Built with Tailwind CSS v4.1 and daisyUI for a polished look
- **⚡ Fast Development**: Vite 6.0 for lightning-fast hot module replacement
- **🧠 Companion Mode**: Friendly wellness tracker that logs workouts, medications, and notes straight into your sheet
- **🛡️ Admin Console**: Built-in audit dashboard to inspect reasoning, plans, and execution logs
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
│   │   └── AdminPanel.tsx        # Admin usage console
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
- Input handling with optional Google Sheets URL field (still available when needed)
- Loading states
- Error handling
- Active sheet indicator with quick link
- Mobile-friendly layout with fixed header/input areas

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
- Status badges (success, warning, needs clarification, errors)
- Sheet detection chips for user messages
- Clarification reminder badges

### AdminPanel

Dedicated admin dashboard that provides:

- Paginated activity stream with status chips
- Detailed reasoning view (plan, code, execution output)
- Sheet context preview and quick links
- Conversation filter and manual refresh controls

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
