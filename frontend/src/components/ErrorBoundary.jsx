import { Component } from 'react';

// Last-resort guard: a render error in one page must never blank the whole
// app. Shows a clear message with a reload button instead of an empty screen.
export default class ErrorBoundary extends Component {
  constructor(props){ super(props); this.state={ error:null }; }
  static getDerivedStateFromError(error){ return { error }; }
  componentDidCatch(error, info){ console.error('Page error:', error, info); }
  render(){
    if(this.state.error){
      return <div className="w-full max-w-[720px] mx-auto px-4 md:px-6 py-10 text-center">
        <h1 className="text-xl font-extrabold">Something went wrong on this page</h1>
        <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-2">The page could not be displayed. Please reload — if it keeps happening, tell the admin what you clicked.</p>
        <button onClick={()=>{ this.setState({error:null}); window.location.reload(); }}
          className="mt-5 bg-[#7C3AED] text-white font-bold px-6 py-3 rounded-full text-sm">Reload page</button>
      </div>;
    }
    return this.props.children;
  }
}
