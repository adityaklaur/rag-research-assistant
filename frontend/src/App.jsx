export default function RAGFrontend() {
  return (
    <div className="min-h-screen bg-slate-950 text-white p-6">
      <div className="max-w-6xl mx-auto">
        <div className="mb-8">
          <h1 className="text-5xl font-bold mb-3 bg-gradient-to-r from-cyan-400 to-blue-500 bg-clip-text text-transparent">
            AI Research Assistant
          </h1>
          <p className="text-slate-400 text-lg">
            Upload documents and ask context-aware questions using your RAG system.
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Upload Section */}
          <div className="lg:col-span-1">
            <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 shadow-2xl">
              <h2 className="text-2xl font-semibold mb-4">Upload Documents</h2>

              <div className="border-2 border-dashed border-slate-700 rounded-2xl p-8 text-center hover:border-cyan-400 transition cursor-pointer">
                <div className="text-5xl mb-4">📄</div>
                <p className="text-slate-300 mb-2">
                  Drag & Drop PDFs or Text Files
                </p>
                <p className="text-slate-500 text-sm mb-4">
                  Supports PDF and TXT files
                </p>

                <input
                  type="file"
                  multiple
                  className="block w-full text-sm text-slate-400"
                />
              </div>

              <button className="w-full mt-5 bg-cyan-500 hover:bg-cyan-600 transition rounded-2xl py-3 font-semibold text-lg shadow-lg">
                Upload & Index
              </button>

              <div className="mt-6">
                <h3 className="text-lg font-medium mb-3">Indexed Documents</h3>

                <div className="space-y-3">
                  <div className="bg-slate-800 rounded-xl p-3 flex items-center justify-between">
                    <div>
                      <p className="font-medium">OperatingSystems.pdf</p>
                      <p className="text-slate-400 text-sm">Indexed Successfully</p>
                    </div>
                    <span className="text-green-400">●</span>
                  </div>

                  <div className="bg-slate-800 rounded-xl p-3 flex items-center justify-between">
                    <div>
                      <p className="font-medium">ResearchPaper.pdf</p>
                      <p className="text-slate-400 text-sm">Indexed Successfully</p>
                    </div>
                    <span className="text-green-400">●</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Chat Section */}
          <div className="lg:col-span-2">
            <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 shadow-2xl flex flex-col h-[750px]">
              <div className="flex items-center justify-between mb-6">
                <div>
                  <h2 className="text-2xl font-semibold">Research Chat</h2>
                  <p className="text-slate-400 text-sm">
                    Ask questions from uploaded documents
                  </p>
                </div>

                <div className="bg-green-500/20 text-green-400 px-4 py-2 rounded-xl text-sm font-medium">
                  ● Gemini Connected
                </div>
              </div>

              {/* Chat Messages */}
              <div className="flex-1 overflow-y-auto space-y-5 pr-2">
                <div className="flex justify-end">
                  <div className="max-w-[75%] bg-cyan-500 rounded-2xl rounded-br-md px-5 py-4 shadow-lg">
                    <p>
                      Explain memory management in operating systems.
                    </p>
                  </div>
                </div>

                <div className="flex justify-start">
                  <div className="max-w-[80%] bg-slate-800 rounded-2xl rounded-bl-md px-5 py-4 border border-slate-700">
                    <p className="leading-relaxed text-slate-200">
                      Memory management is a core operating system function responsible for managing RAM allocation and deallocation for processes. It ensures efficient utilization of memory resources while preventing conflicts between running programs.
                    </p>

                    <div className="mt-4 border-t border-slate-700 pt-3">
                      <p className="text-sm text-slate-400 mb-2">Sources Used</p>

                      <div className="flex flex-wrap gap-2">
                        <span className="bg-slate-700 px-3 py-1 rounded-lg text-sm">
                          OperatingSystems.pdf
                        </span>
                        <span className="bg-slate-700 px-3 py-1 rounded-lg text-sm">
                          Chapter 5
                        </span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              {/* Input */}
              <div className="mt-6">
                <div className="flex gap-3">
                  <input
                    type="text"
                    placeholder="Ask anything about your uploaded documents..."
                    className="flex-1 bg-slate-800 border border-slate-700 rounded-2xl px-5 py-4 outline-none focus:border-cyan-400 text-white"
                  />

                  <button className="bg-cyan-500 hover:bg-cyan-600 transition px-6 rounded-2xl font-semibold shadow-lg">
                    Send
                  </button>
                </div>

                <div className="mt-4 flex flex-wrap gap-3">
                  <button className="bg-slate-800 hover:bg-slate-700 px-4 py-2 rounded-xl text-sm transition">
                    Summarize document
                  </button>

                  <button className="bg-slate-800 hover:bg-slate-700 px-4 py-2 rounded-xl text-sm transition">
                    Key topics
                  </button>

                  <button className="bg-slate-800 hover:bg-slate-700 px-4 py-2 rounded-xl text-sm transition">
                    Important questions
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="mt-8 text-center text-slate-500 text-sm">
          Built with FastAPI • Gemini • ChromaDB • LangChain
        </div>
      </div>
    </div>
  )
}
